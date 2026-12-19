import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const sample = fileURLToPath(new URL('../../reports/generated/sample_executive_audit.pdf', import.meta.url))
const problems = new WeakMap()
test.beforeEach(async ({ page, baseURL }) => {
  const errors = []
  problems.set(page, errors)
  page.on('pageerror', (err) => errors.push(err.message))
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text().slice(0, 150))
  })
  page.on('request', (r) => {
    const url = new URL(r.url())
    if (
      url.origin !== baseURL ||
      !/^\/(?:transactions|controls|evaluation|audit|assets\/[\w.-]+)?$/.test(url.pathname) ||
      r.method() !== 'GET' ||
      ['xhr', 'fetch', 'websocket', 'eventsource'].includes(r.resourceType())
    )
      errors.push(r.method() + ' ' + url.pathname)
  })
  page.on('websocket', () => errors.push('socket'))
})
test.afterEach(async ({ page }) => {
  expect(problems.get(page)).toEqual([])
})
test('deep links refresh with no service, mutation, auth or off-site requests', async ({ page }, info) => {
  for (const [path, title] of Object.entries({
    '/': 'Executive overview',
    '/transactions': 'Transaction explorer',
    '/controls': 'Internal controls',
    '/evaluation': 'AI evaluation',
    '/audit': 'Audit & remediation',
  })) {
    const response = await page.goto(path)
    expect(response.headers()['content-security-policy']).toContain("connect-src 'none'")
    await page.reload()
    await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()
    await expect(page.getByText('Read-only demo')).toBeVisible()
    await expect(page.locator('form,input[type=file],input[type=password]')).toHaveCount(0)
    await page.evaluate(() => document.fonts.ready)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy()
    if (path === '/') await page.screenshot({ path: info.outputPath('overview.png'), fullPage: true })
  }
  expect(await page.context().cookies()).toEqual([])
})
test('reconcile aggregate, filter departments, inspect evidence and reset', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('$3,368,588,825.85')).toBeVisible()
  await expect(page.getByText('312', { exact: true })).toBeVisible()
  await page.getByLabel('Department', { exact: true }).selectOption('1')
  await expect(page.getByText('100,000', { exact: true })).toHaveCount(0)
  await page.getByLabel('Monthly measure').selectOption('missing')
  await page.locator('.column').first().click()
  await expect(page.getByLabel('Month', { exact: true })).toHaveValue('1')
  await expect(page.getByLabel('Department', { exact: true })).toHaveValue('1')
  await page.getByRole('link', { name: 'Reset' }).click()
  await page.getByRole('searchbox').fill('no-match')
  await expect(page.getByText('No matching sample invoices.')).toBeVisible()
  await page.getByRole('searchbox').clear()
  await page.getByLabel('Missing order').check()
  await page
    .getByRole('button', { name: /Inspect INV/ })
    .first()
    .click()
  await expect(page.getByRole('dialog')).toContainText('Missing · RC-003')
  await page.getByRole('button', { name: 'Close', exact: true }).click()
  await page.getByRole('link', { name: 'Overview' }).click()
  await page.locator('.heat a').first().click()
  await expect(page.getByLabel('Department', { exact: true })).toHaveValue('1')
})
test('control filters, model comparison, retrieval and exact PDF bytes', async ({ page }) => {
  await page.goto('/controls')
  await expect(page.getByRole('button', { name: /Review RC/ })).toHaveCount(20)
  await expect(page.getByText('K15', { exact: true })).toBeVisible()
  await page.getByLabel('Severity', { exact: true }).selectOption('critical')
  await expect(page.getByRole('button', { name: /Review RC/ })).toHaveCount(3)
  await page.getByRole('button', { name: 'Review RC-007' }).click()
  await expect(page.getByRole('dialog')).toContainText('357 exceptions')
  await page.keyboard.press('Escape')
  await page.getByRole('link', { name: 'AI results' }).click()
  await expect(page.getByText('55.42%', { exact: false })).toBeVisible()
  await page.getByLabel('Model', { exact: true }).selectOption('baseline')
  await expect(page.getByText('32.71%', { exact: false })).toBeVisible()
  await expect(page.getByText('52/52')).toBeVisible()
  await page.getByRole('link', { name: 'Audit', exact: true }).click()
  await expect(page.getByText(/F-001/)).toBeVisible()
  const download = page.waitForEvent('download')
  await page.getByText('Download audit PDF').click()
  expect(readFileSync(await (await download).path())).toEqual(readFileSync(sample))
})
