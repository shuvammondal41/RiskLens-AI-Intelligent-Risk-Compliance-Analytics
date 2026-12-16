import { execFileSync } from 'node:child_process'
import { expect, test } from '@playwright/test'
import { AxeBuilder } from '@axe-core/playwright'
import { fixtureResponse } from './workspace-fixture.mjs'

const permissions = JSON.parse(execFileSync(process.env.PYTHON || 'python3', ['-c', [
  'import json',
  'from app.modules.identity.permissions import permissions_for, ROLE_NAMES',
  'print(json.dumps({role:permissions_for(role) for role in ROLE_NAMES}))',
].join('\n')], { env: { ...process.env, PYTHONPATH: 'backend' }, encoding: 'utf-8' }))

async function signIn(page, role = 'admin', path = '/') {
  const requests = []
  await page.route('**/api/v1/**', async route => {
    const req = route.request()
    const url = new URL(req.url())
    requests.push(url.pathname)
    if (url.search) requests.push(url.pathname + url.search)
    const { status, data } = fixtureResponse(url, { method: req.method(), headers: req.headers() }, role, permissions[role])
    const headers = {}
    if (url.pathname === '/api/v1/auth/login') headers['set-cookie'] = 'risklens_csrf=browser-test; Path=/; SameSite=Strict'
    if (url.pathname === '/api/v1/auth/logout') headers['set-cookie'] = 'risklens_csrf=; Max-Age=0; Path=/'
    await route.fulfill(data === null ? { status, headers } : { status, headers, json: data })
  })
  await page.goto(path)
  await expect(page).toHaveURL(/\/sign-in$/)
  await page.getByLabel('Work email').fill('synthetic@example.invalid')
  await page.getByLabel('Password', { exact: true }).fill('test input only')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('button', { name: /Account menu/ })).toBeVisible()
  return requests
}

async function checkWidth(page) {
  expect(await page.evaluate(() =>
    Math.max(window.innerWidth, document.documentElement.scrollWidth) - document.documentElement.clientWidth
  )).toBeLessThanOrEqual(1)
}

test('desktop reporting, keyboard navigation, theme and explicit sign-out', async ({ page }) => {
  const requests = await signIn(page)
  const nav = page.getByRole('navigation', { name: 'Main navigation' })
  await expect(nav.getByRole('link')).toHaveCount(16)
  await expect(page.getByText('Duplicate invoice settlement')).toBeVisible()
  await checkWidth(page)
  const results = await new AxeBuilder({ page }).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
  expect(results.violations.map(v => v.id)).toEqual([])
  await page.getByRole('button', { name: 'Collapse sidebar' }).click()
  await page.getByRole('link', { name: 'Risk Register', exact: true }).first().focus()
  await page.keyboard.press('Control+k')
  const search = page.getByRole('combobox', { name: 'Search pages' })
  await expect(search).toBeFocused()
  await search.fill('transactions')
  await search.press('Enter')
  await expect(page.getByRole('heading', { name: 'Transactions' })).toBeVisible()
  await expect(page.getByText('USD 19,820.3500').first()).toBeVisible()
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page.getByText('INV-2025')).toBeVisible()
  await page.getByRole('searchbox', { name: 'Invoice or vendor' }).fill('Cobalt')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page.getByText('Meridian Paper')).toHaveCount(0)
  await page.getByRole('button', { name: 'Switch to dark theme' }).click()
  await page.reload()
  await expect(page.getByRole('button', { name: 'Switch to light theme' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Expand sidebar' })).toBeVisible()
  expect(requests).toContain('/api/v1/auth/refresh')
  const account = page.getByRole('button', { name: /Account menu/ })
  await account.press('Enter')
  await page.getByRole('menuitem', { name: 'My profile' }).press('Enter')
  await expect(page.getByRole('dialog', { name: 'My profile' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(account).toBeFocused()
  await account.click()
  await page.getByRole('menuitem', { name: 'Sign out' }).click()
  await expect(page.getByText('You’ve signed out.')).toBeVisible()
  await page.goBack()
  await expect(nav).toHaveCount(0)
})

test('control execution form sends a scoped request and reports queue state', async ({ page }) => {
  await signIn(page)
  let submitted
  await page.route('**/api/v1/control-runs', async route => {
    if (route.request().method() === 'POST') {
      submitted = route.request().postDataJSON()
      await route.fulfill({ status: 202, json: { run_ids: ['synthetic-run'] } })
    } else await route.fulfill({ json: [] })
  })
  await page.getByRole('link', { name: 'Internal Controls', exact: true }).click()
  await page.getByRole('combobox', { name: 'Control' }).selectOption('RC-001')
  await page.getByRole('textbox', { name: 'Start' }).fill('2026-01-01')
  await page.getByRole('textbox', { name: 'End' }).fill('2026-01-31')
  await page.getByRole('button', { name: 'Run control' }).click()
  await expect(page.getByText('Execution queued. Refresh history to track the result.')).toBeVisible()
  expect(submitted.dataset_id).toBe('53649571-3048-45e7-a0ee-58eb5ae33a4f')
  expect(submitted.controls).toEqual(['RC-001'])
  expect(submitted.start).toBe('2026-01-01')
})

test('risk register search and status filter request the server and clear cleanly', async ({ page }) => {
  const requests = await signIn(page)
  await page.getByRole('link', { name: 'Risk Register', exact: true }).click()
  await expect(page.getByText('Duplicate invoice settlement')).toBeVisible()
  await page.getByRole('searchbox', { name: 'Search risks' }).fill('vendor')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page.getByText('Unauthorized vendor bank changes')).toBeVisible()
  await expect(page.getByText('Duplicate invoice settlement')).toHaveCount(0)
  expect(requests.some(value => value.includes('/api/v1/risks?') && value.includes('search=vendor'))).toBe(true)
  await page.getByRole('combobox', { name: 'Risk status' }).selectOption('closed')
  await expect(page.getByText('No matching risks')).toBeVisible()
  await page.getByRole('button', { name: 'Clear', exact: true }).click()
  await expect(page.getByText('Duplicate invoice settlement')).toBeVisible()
})

test('risk creation validates and sends the scoped profile', async ({ page }) => {
  await signIn(page)
  let body
  await page.route('**/api/v1/risks', async route => {
    if (route.request().method() === 'POST') {
      body = route.request().postDataJSON()
      await route.fulfill({ status: 201, json: { id: 'new-risk' } })
    } else await route.fulfill({ json: [] })
  })
  await page.getByRole('link', { name: 'Risk Register', exact: true }).click()
  await page.getByRole('button', { name: 'Create risk' }).click()
  const dialog = page.getByRole('dialog', { name: 'Create risk' })
  await dialog.getByLabel('Risk code').fill('RSK-NEW')
  await dialog.getByLabel('Title').fill('Synthetic payment risk')
  await dialog.getByLabel('Category').fill('Financial')
  await dialog.getByLabel('Business process').fill('Payments')
  await dialog.getByLabel('Owner ID').fill('b7433dbe-23a5-49bd-a29a-519ecf29fba8')
  await dialog.getByLabel('Department ID').fill('164fd6b8-e6a8-459c-9a49-9feebc779f72')
  await dialog.getByLabel('Risk policy').selectOption('e89e7c77-7559-4985-87b4-b52bfe502fd5')
  await dialog.getByLabel('Review date').fill('2027-01-15')
  await dialog.getByLabel('Description').fill('Synthetic duplicate settlement scenario')
  await dialog.getByLabel('Root cause').fill('Manual handoff')
  await dialog.getByLabel('Mitigation strategy').fill('Independent review')
  await dialog.getByLabel('Rationale').fill('Documented for synthetic demo')
  await dialog.getByRole('button', { name: 'Create risk' }).click()
  await expect(dialog).toHaveCount(0)
  expect(body.dataset_id).toBe('53649571-3048-45e7-a0ee-58eb5ae33a4f')
  expect(body.code).toBe('RSK-NEW')
  expect(body.appetite_limit).toBeNull()
})

test('audit engagement form validates the period and sends scoped data', async ({ page }) => {
  await signIn(page)
  let body
  await page.route('**/api/v1/audits/engagements', async route => {
    if (route.request().method() === 'POST') {
      body = route.request().postDataJSON()
      await route.fulfill({ status: 201, json: { id: 'engagement' } })
    } else await route.fulfill({ json: [] })
  })
  await page.getByRole('link', { name: 'Audit Management', exact: true }).click()
  await page.getByRole('button', { name: 'Create engagement' }).click()
  const dialog = page.getByRole('dialog', { name: 'Create audit engagement' })
  await dialog.getByLabel('Engagement code').fill('AUD-NEW')
  await dialog.getByLabel('Title').fill('Synthetic audit')
  await dialog.getByLabel('Department ID').fill('164fd6b8-e6a8-459c-9a49-9feebc779f72')
  await dialog.getByLabel('Lead auditor ID').fill('b7433dbe-23a5-49bd-a29a-519ecf29fba8')
  await dialog.getByLabel('Period start').fill('2026-01-01')
  await dialog.getByLabel('Period end').fill('2026-12-31')
  await dialog.getByLabel('Business processes (comma separated)').fill('Procurement, Payments')
  await dialog.getByLabel('Scope').fill('Synthetic invoices')
  await dialog.getByLabel('Objectives').fill('Inspect approval evidence')
  await dialog.getByLabel('Rationale').fill('Annual plan')
  await dialog.getByRole('button', { name: 'Create engagement' }).click()
  await expect(dialog).toHaveCount(0)
  expect(body.dataset_id).toBe('53649571-3048-45e7-a0ee-58eb5ae33a4f')
  expect(body.business_processes).toEqual(['Procurement', 'Payments'])
})

test('aggregates change with the period and export numeric columns only', async ({ page }) => {
  await signIn(page)
  await page.getByRole('link', { name: 'Reports', exact: true }).click()
  await page.getByLabel('Reporting period').selectOption('6')
  await page.getByRole('button', { name: 'View data' }).click()
  await expect(page.getByRole('dialog').locator('tbody tr')).toHaveCount(6)
  await page.keyboard.press('Escape')
  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export CSV' }).click()
  const stream = await (await downloadPromise).createReadStream()
  const chunks = []
  for await (const chunk of stream) chunks.push(chunk)
  const csv = Buffer.concat(chunks).toString('utf-8')
  expect(csv.split('\r\n')).toHaveLength(7)
  expect(csv).not.toContain('Duplicate invoice settlement')
  await page.getByRole('link', { name: 'Risk Heatmap', exact: true }).click()
  await page.getByRole('button', { name: /Likelihood 5, impact 5/ }).click()
  await expect(page.getByRole('dialog', { name: 'Risk concentration' })).toBeVisible()
})

for (const [role, count] of [['analyst', 14], ['auditor', 14], ['viewer', 4]]) {
  test(role + ' cannot open restricted administration routes', async ({ page }) => {
    const requests = await signIn(page, role, '/users')
    const nav = page.getByRole('navigation', { name: 'Main navigation' })
    await expect(nav.getByRole('link')).toHaveCount(count)
    await expect(nav.getByText('Users')).toHaveCount(0)
    await expect(page.getByRole('heading', { name: 'Executive Dashboard' })).toBeVisible()
    await expect(page.getByText('Financial transactions')).toBeVisible()
    await expect(page.getByRole('button', { name: /Export/ })).toHaveCount(0)
    await page.goto('/audit-logs')
    await expect(page.getByRole('heading', { name: 'Access restricted', level: 1 })).toBeVisible()
    expect(requests).not.toContain('/api/v1/users')
    expect(requests).not.toContain('/api/v1/audit-logs')
    if (role === 'viewer') expect(requests).not.toContain('/api/v1/risks')
  })
}

for (const width of [320, 390, 768]) {
  test('mobile menu and record drawer at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 844 })
    await signIn(page)
    await expect(page.getByText('Duplicate invoice settlement')).toBeVisible()
    await checkWidth(page)
    const open = page.getByRole('button', { name: 'Open navigation' })
    await open.click()
    await page.keyboard.press('Escape')
    await expect(open).toBeFocused()
    await open.click()
    await page.getByRole('dialog').getByRole('link', { name: 'Internal Controls' }).click()
    await page.getByRole('button', { name: 'View details for RC-001' }).click()
    await expect(page.getByRole('dialog').getByText('Duplicate invoice detection')).toBeVisible()
    await checkWidth(page)
    await page.keyboard.press('Escape')
    await expect(page.getByRole('dialog')).toHaveCount(0)
  })
}

test('revocation removes private UI and requires login again', async ({ page }) => {
  await signIn(page, 'admin', '/users')
  await expect(page.getByText('***@example.invalid')).toBeVisible()
  await page.route(url => url.pathname === '/api/v1/users', route => route.fulfill({ status: 401 }))
  await page.getByRole('button', { name: 'Refresh' }).click()
  await expect(page.getByRole('heading', { name: 'Session expired' })).toBeVisible()
  await expect(page.getByText('***@example.invalid')).toHaveCount(0)
})

for (const width of [1440, 390]) {
  test('every workspace destination loads through the visible navigation at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await signIn(page)
    const mobile = width < 1024
    const open = page.getByRole('button', { name: 'Open navigation' })
    const nav = page.getByRole('navigation', { name: 'Main navigation' })
    if (mobile) await open.click()
    const titles = await nav.getByRole('link').allTextContents()
    expect(titles).toHaveLength(16)
    for (const title of titles) {
      if (mobile && !(await nav.isVisible())) await open.click()
      await nav.getByRole('link', { name: title, exact: true }).click()
      await expect(page.getByRole('heading', { name: title, level: 1, exact: true })).toBeVisible()
      await expect(page.locator('main [role=status] .sr-only')).toHaveCount(0)
      await expect(page.locator('main [role=alert]')).toHaveCount(0)
      await checkWidth(page)
    }
  })
}

test('client reporting downloads authorized datasets and audit PDF', async ({ page }) => {
  await signIn(page)
  await page.route('**/api/v1/reports/exports/**', async route => {
    await route.fulfill({ status: 200, headers: { 'content-type': 'text/csv', 'x-rows-returned': '1' }, body: 'invoice_id,currency\r\nsynthetic,USD\r\n' })
  })
  await page.route('**/api/v1/reports/audits/*.pdf', async route => {
    await route.fulfill({ status: 200, headers: { 'content-type': 'application/pdf' }, body: '%PDF-1.4\n%%EOF' })
  })
  await page.getByRole('link', { name: 'Reports', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Client reporting downloads' })).toBeVisible()
  await page.getByLabel('Export dataset').selectOption('transactions')
  await page.getByLabel('Export format').selectOption('csv')
  const csvPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download dataset' }).click()
  const csvFile = await csvPromise
  expect(csvFile.suggestedFilename()).toMatch(/^risklens-transactions-0\.csv$/)
  await page.getByLabel('Audit engagement').selectOption('audit')
  const pdfPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download audit PDF' }).click()
  const pdfFile = await pdfPromise
  expect(pdfFile.suggestedFilename()).toBe('risklens-audit-audit.pdf')
})

test('viewer can consult reports without export controls', async ({ page }) => {
  await signIn(page, 'viewer')
  await page.getByRole('link', { name: 'Reports', exact: true }).click()
  await expect(page.getByText('Detailed exports are unavailable for your role.')).toBeVisible()
  await expect(page.getByRole('button', { name: /Download dataset|Download audit PDF/ })).toHaveCount(0)
})

test('export denial releases the download form without saving a file', async ({ page }) => {
  await signIn(page)
  const downloads = []
  page.on('download', file => downloads.push(file))
  await page.route('**/api/v1/reports/exports/**', route => route.fulfill({ status: 403, body: '{}' }))
  await page.getByRole('link', { name: 'Reports', exact: true }).click()
  const download = page.getByRole('button', { name: 'Download dataset' })
  await download.click()
  await expect(page.getByText('Download failed (HTTP 403).')).toBeVisible()
  await expect(download).toBeEnabled()
  expect(downloads).toEqual([])
})
