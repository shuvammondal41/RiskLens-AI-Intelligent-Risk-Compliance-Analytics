import { test, expect } from '@playwright/test'
import { readFile } from 'node:fs/promises'

test.beforeEach(async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Work email').fill(process.env.QA_EMAIL)
  await page.getByLabel('Password', { exact: true }).fill(process.env.QA_PASSWORD)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('button', { name: /Account menu/ })).toBeVisible()
})

test('sign in, page, inspect a stored invoice, refresh, export and sign out', async ({ page }) => {
  const serverErrors = []
  page.on('response', response => {
    if (response.status() >= 500) serverErrors.push(new URL(response.url()).pathname)
  })
  await page.getByRole('link', { name: 'Transactions', exact: true }).first().click()
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page.getByText(/Page 2 ·/)).toBeVisible()
  await page.getByRole('searchbox', { name: 'Invoice or vendor' }).fill(process.env.QA_INVOICE)
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page.getByText(process.env.QA_INVOICE, { exact: true }).first()).toBeVisible()
  await page.getByRole('button', { name: /View details for/ }).first().click()
  await expect(page.getByRole('heading', { name: 'Risk flags and evidence' })).toBeVisible()
  await page.keyboard.press('Escape')
  const refresh = page.waitForResponse(r => r.url().endsWith('/api/v1/auth/refresh'))
  await page.reload()
  expect((await refresh).ok()).toBe(true)
  await page.getByRole('link', { name: 'Reports', exact: true }).click()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download dataset' }).click()
  const csv = await readFile(await (await download).path(), 'utf8')
  expect(csv).toContain(process.env.QA_INVOICE)
  expect(csv.trim().split(/\r?\n/)).toHaveLength(121)
  await page.getByRole('button', { name: /Account menu/ }).click()
  await page.getByRole('menuitem', { name: 'Sign out' }).click()
  await expect(page.getByText('You’ve signed out.')).toBeVisible()
  expect(serverErrors).toEqual([])
})

test('all navigation destinations load against the migrated database', async ({ page }) => {
  const failures = []
  page.on('response', response => {
    const path = new URL(response.url()).pathname
    if (path.startsWith('/api/') && response.status() >= 400) failures.push([path, response.status()])
  })
  page.on('pageerror', error => failures.push(error.name))
  const nav = page.getByRole('navigation', { name: 'Main navigation' })
  const titles = await nav.getByRole('link').allTextContents()
  expect(titles).toHaveLength(16)
  for (const title of titles) {
    await nav.getByRole('link', { name: title, exact: true }).click()
    await expect(page.getByRole('heading', { name: title, level: 1, exact: true })).toBeVisible()
    await expect(page.locator('main [role=status] .sr-only')).toHaveCount(0)
    await expect.soft(page.locator('main [role=alert]'), title).toHaveCount(0, { timeout: 1000 })
  }
  expect(failures).toEqual([])
})

test('run a missing-order control and inspect persisted exception evidence', async ({ page }) => {
  await page.getByRole('link', { name: 'Internal Controls', exact: true }).click()
  await page.getByRole('combobox', { name: 'Control' }).selectOption('RC-003')
  await page.getByLabel('Start', { exact: true }).fill('2025-01-01')
  await page.getByLabel('End', { exact: true }).fill('2025-12-31')
  await page.getByRole('button', { name: 'Run control' }).click()
  await expect(page.getByText(/Execution queued/)).toBeVisible()
  await expect(async () => {
    await page.getByRole('button', { name: 'Refresh history' }).click()
    await expect(page.getByText(/Succeeded ·/i)).toBeVisible({ timeout: 1000 })
  }).toPass({ timeout: 12000 })
  await page.getByRole('button', { name: 'View results' }).click()
  const drawer = page.getByRole('dialog', { name: 'Control execution' })
  await expect(drawer.getByText('Status: succeeded')).toBeVisible()
  const exceptions = drawer.getByRole('button', { name: 'Evidence', exact: true })
  await expect(exceptions).toHaveCount(3)
  await exceptions.first().click()
  await expect(drawer.locator('pre')).toContainText('No linked purchase order')
})
