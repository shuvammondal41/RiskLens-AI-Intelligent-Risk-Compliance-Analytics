import { test, expect } from '@playwright/test'
import { randomBytes } from 'node:crypto'
import { readFile } from 'node:fs/promises'

test.use({ actionTimeout: 8000 })

const button = (root, name) => root.getByRole('button', { name, exact: true })
const choice = (root, name) => root.getByRole('combobox', { name, exact: true })
const field = (root, name) => root.getByLabel(name, { exact: true })
const dialog = (page, name) => page.getByRole('dialog', { name, exact: true })
const open = async (page, name) => {
  await page.getByRole('link', { name, exact: true }).first().click()
  await expect(page.getByRole('heading', { name, level: 1, exact: true })).toBeVisible()
}
async function fill(root, values) {
  for (const [name, value] of Object.entries(values)) await field(root, name).fill(value)
}

async function signIn(page, staff) {
  await page.goto('/')
  await fill(page, { 'Work email': process.env['QA_' + staff + '_EMAIL'], Password: process.env['QA_' + staff + '_PASSWORD'] })
  await button(page, 'Sign in').click()
  await expect(page.getByRole('button', { name: /Account menu/ })).toBeVisible()
}

async function send(page, root, title, suffix, expected) {
  const pending = page.waitForResponse(r => ['POST', 'PUT'].includes(r.request().method()) &&
    new URL(r.url()).pathname.endsWith(suffix))
  await button(root, title).click()
  const res = await pending
  if (expected) expect(res.status()).toBe(expected)
  else expect(res.ok(), title + ' returned ' + res.status()).toBeTruthy()
  return res
}

async function inspect(page, code) {
  await button(page, 'View details for ' + code).click()
}
async function engagement(page) {
  await open(page, 'Audit Management')
  await inspect(page, 'FA-01')
  return dialog(page, 'Audit engagement')
}
async function finding(page) {
  const panel = await engagement(page)
  await button(panel, 'Inspect').click()
  const detail = dialog(page, 'Audit finding')
  await expect(detail.getByText('Missing approval', { exact: true }).first()).toBeVisible()
  return detail
}

async function attach(page, root, purpose) {
  const name = purpose + '.txt'
  const bytes = Buffer.from('Synthetic ' + purpose + ' audit evidence for FA-01.')
  await field(root, 'Text or CSV file').setInputFiles({ name, mimeType: 'text/plain', buffer: bytes })
  await choice(root, 'Purpose').selectOption(purpose)
  const result = await send(page, root, 'Upload evidence', '/evidence')
  await expect(root.getByText(name + ' · attachment')).toBeVisible()
  const download = page.waitForEvent('download')
  await button(root.getByRole('listitem').filter({ hasText: name }), 'Download').first().click()
  expect(await readFile(await (await download).path())).toEqual(bytes)
  return (await result.json()).id
}

async function act(page, root, action, destination) {
  await choice(root, 'Action').selectOption(action)
  await field(root, 'Rationale or response').fill('Independent synthetic QA record ' + action)
  await send(page, root, 'Record action', action === 'management_response' ? '/responses' : '/actions')
  await expect(root.getByText('Status: ' + destination, { exact: true })).toBeVisible()
}

test('audit engagement, independent decision, proof of remediation and verified closure', async ({ page, browser }) => {
  test.setTimeout(90000)
  const owner = await browser.newPage()
  const reviewer = await browser.newPage()
  try {
    await signIn(page, 'LEAD')
    await open(page, 'Audit Management')
    await button(page, 'Create engagement').click()
    const create = dialog(page, 'Create audit engagement')
    await fill(create, { 'Engagement code': 'FA-01', Title: 'Payables controls', 'Period start': '2025-01-01',
      'Period end': '2025-12-31', Scope: 'Invoices', Objectives: 'Check authorizations',
      'Business processes (comma separated)': 'Procurement, Invoicing', Rationale: 'Annual synthetic audit' })
    await send(page, create, 'Create engagement', '/engagements')
    await inspect(page, 'FA-01')
    const panel = dialog(page, 'Audit engagement')
    await expect(button(panel, 'Create finding')).toHaveCount(0)
    await fill(panel, { 'Auditor ID': process.env.QA_REVIEWER_ID, 'Engagement rationale': 'Independent review' })
    await send(page, panel, 'Apply engagement action', '/actions')
    await expect(panel.getByText('Assigned · ' + process.env.QA_REVIEWER_ID)).toBeVisible()
    await choice(panel, 'Engagement action').selectOption('activate')
    await field(panel, 'Engagement rationale').fill('Fieldwork authorized')
    await send(page, panel, 'Apply engagement action', '/actions')
    await button(panel, 'Create finding').click()
    await fill(panel, { Title: 'Missing approval', Condition: 'Approval absent', Criteria: 'Approval required',
      'Root cause': 'Unassigned approver', 'Business consequence': 'Unsupported purchases', 'Exposure basis': 'Invoice face amount',
      Recommendation: 'Assign approver', 'Control owner ID': process.env.QA_OWNER_ID, Deadline: '2098-12-31',
      'Financial exposure (optional)': '190.25', 'Currency (optional)': 'USD', Rationale: 'Inspection of journal' })
    await choice(panel, 'Severity').selectOption('high')
    await send(page, panel, 'Create finding', '/findings')
    await button(panel, 'Inspect').click()
    const draft = dialog(page, 'Audit finding')
    await attach(page, draft, 'support')
    await signIn(owner, 'OWNER')
    await act(owner, await finding(owner), 'management_response', 'draft')
    await page.reload()
    const submitted = await finding(page)
    await act(page, submitted, 'submit', 'under_review')
    await choice(submitted, 'Action').selectOption('approve')
    await field(submitted, 'Rationale or response').fill('Self review must be denied')
    await send(page, submitted, 'Record action', '/actions', 403)
    await signIn(reviewer, 'REVIEWER')
    const approved = await finding(reviewer)
    await act(reviewer, approved, 'approve', 'approved')
    await expect(button(approved, 'Create task')).toHaveCount(0)
    await owner.reload()
    const remediation = await finding(owner)
    await fill(remediation, { Description: 'Repair workflow', 'Owner ID': process.env.QA_OWNER_ID, 'Due date': '2098-11-30' })
    await send(owner, remediation, 'Create task', '/tasks')
    await expect(remediation.getByText('Repair workflow').first()).toBeVisible()
    await act(owner, remediation, 'start_remediation', 'remediation_in_progress')
    const proof = await attach(owner, remediation, 'remediation')
    await owner.reload()
    await open(owner, 'Remediation')
    await inspect(owner, 'Missing approval')
    const progress = dialog(owner, 'Missing approval')
    await fill(progress, { 'Progress percent': '100', Rationale: 'Evidence attached' })
    await expect(button(progress, 'Save progress')).toBeDisabled()
    await choice(progress, 'Completion evidence').selectOption(proof)
    await send(owner, progress, 'Save progress', '/progress')
    await expect(progress.getByText('Task updated.')).toBeVisible()
    await owner.reload()
    await act(owner, await finding(owner), 'request_validation', 'validation')
    await reviewer.reload()
    await open(reviewer, 'Remediation')
    await inspect(reviewer, 'Missing approval')
    const verify = dialog(reviewer, 'Missing approval')
    await choice(verify, 'Verification').selectOption('true')
    await field(verify, 'Rationale').fill('Independently verified proof')
    await send(reviewer, verify, 'Verify closure', '/verification')
    await expect(button(verify, 'Verify closure')).toHaveCount(0)
    await reviewer.reload()
    const closing = await finding(reviewer)
    const validation = await attach(reviewer, closing, 'validation')
    await choice(closing, 'Action').selectOption('close')
    await choice(closing, 'Closure evidence').selectOption(validation)
    await act(reviewer, closing, 'close', 'closed')
    await page.reload()
    const end = await engagement(page)
    await choice(end, 'Engagement action').selectOption('complete')
    await field(end, 'Engagement rationale').fill('Verified all findings')
    await send(page, end, 'Apply engagement action', '/actions')
    await expect(end.getByText('Engagement status: completed')).toBeVisible()
    await page.keyboard.press('Escape')
    await open(page, 'Reports')
    await choice(page, 'Audit engagement').selectOption({ label: 'Payables controls' })
    const md = page.waitForEvent('download', { timeout: 15000 })
    await button(page, 'Download Markdown snapshot').click()
    expect((await readFile(await (await md).path())).toString()).toContain('## Executive summary')
    const pdf = page.waitForEvent('download', { timeout: 10000 })
    await button(page, 'Download audit PDF').click()
    expect((await readFile(await (await pdf).path())).subarray(0, 5).toString()).toBe('%PDF-')
  } finally {
    await Promise.all([owner.close(), reviewer.close()])
  }
})

test('register, assess and mitigate an owned risk, then reconcile it to the heatmap', async ({ page }) => {
  await signIn(page, 'OWNER')
  await open(page, 'Internal Controls')
  await choice(page, 'Control').selectOption('RC-001')
  await fill(page, { Start: '2025-01-01', End: '2025-12-31' })
  await send(page, page, 'Run control', '/control-runs')
  const run = page.getByRole('listitem').filter({ has: button(page, 'View results') })
  await expect(async () => {
    await button(page, 'Refresh history').click()
    await expect(run).toContainText(/Succeeded ·/i, { timeout: 1000 })
  }).toPass({ timeout: 12000 })
  const definition = (await run.locator('span').first().innerText()).split(' · ')[1]
  await open(page, 'Risk Register')
  await button(page, 'Create risk').click()
  const form = dialog(page, 'Create risk')
  await choice(form, 'Risk policy').selectOption({ label: 'Version 1' })
  await choice(form, 'Category').selectOption('financial')
  await fill(form, { 'Risk code': 'FA-RISK', Title: 'Duplicate settlement', Description: 'A second disbursement',
    'Business process': 'Procurement', 'Root cause': 'Missing matching rule', 'Mitigation strategy': 'Match before payment',
    'Review date': '2098-08-31', Rationale: 'Based on reconciliation' })
  await send(page, form, 'Create risk', '/risks')
  await field(page, 'Search risks').fill('FA-RISK')
  await button(page, 'Search').click()
  await inspect(page, 'FA-RISK')
  const risk = dialog(page, 'Duplicate settlement')
  await button(risk, 'Edit risk').click()
  const edit = dialog(page, 'Edit risk')
  await edit.getByRole('textbox', { name: 'Description', exact: true }).fill('Payment reprocessed in error')
  await field(edit, 'Rationale').fill('Updated after owner review')
  await button(edit, 'Save changes').click()
  await expect(edit).toHaveCount(0)
  await expect(risk.getByText('Payment reprocessed in error').first()).toBeVisible()
  await field(risk, 'Evidence note').fill('Initial review of the accounts payable register')
  await send(page, risk, 'Add evidence note', '/evidence')
  await expect(risk.getByText('Evidence recorded.')).toBeVisible()
  const assessment = risk.locator('section').filter({ hasText: 'Assess risk' }).last()
  for (const [name, value] of [['Likelihood', '3'], ['Financial impact', '4'], ['Operational impact', '2']]) {
    await choice(assessment, name).selectOption(value)
  }
  await fill(assessment, { 'Control effectiveness': '0.4', Rationale: 'Tested three-way match' })
  await send(page, assessment, 'Record assessment', '/assessments', 422)
  await expect(assessment.getByRole('alert')).toBeVisible()
  await fill(risk, { 'Control definition ID': definition, 'Mapping rationale': 'Duplicate invoice review in this department' })
  await send(page, risk, 'Map control', '/controls')
  await expect(risk.getByText('Control mapped.')).toBeVisible()
  await send(page, assessment, 'Record assessment', '/assessments')
  await expect(assessment.getByText(/Assessment recorded/)).toBeVisible()
  const decision = risk.locator('section').filter({ hasText: 'Mitigation and decision' }).last()
  await choice(decision, 'Action').selectOption('mitigate')
  await field(decision, 'Rationale').fill('Implement duplicate check')
  await send(page, decision, 'Record action', '/actions')
  await expect(decision.getByText('Action recorded.')).toBeVisible()
  await page.keyboard.press('Escape')
  await choice(page, 'Risk status').selectOption('mitigating')
  await expect(page.getByText('Mitigating', { exact: true }).last()).toBeVisible()
  await button(page, 'Clear').click()
  await open(page, 'Risk Heatmap')
  const grid = page.getByRole('grid')
  await expect(grid.getByRole('button')).toHaveCount(25)
  await grid.getByRole('button', { name: /Likelihood 3, impact 4, 1 risks/ }).click()
  await expect(dialog(page, 'Risk concentration').getByText('Likelihood 3 · Impact 4')).toBeVisible()
})

test('admin creates and disables an account and checks its audit trail', async ({ page }) => {
  await signIn(page, 'MANAGER')
  await open(page, 'Users')
  await button(page, 'Create user').click()
  const form = dialog(page, 'Create user')
  await fill(form, { Email: 'testviewer@audit.example.invalid', 'Display name': 'QA Reader',
    'Department ID': process.env.QA_DEPARTMENT, Password: randomBytes(24).toString('hex') })
  await choice(form, 'Role').selectOption('viewer')
  await send(page, form, 'Create user', '/users')
  await field(page, 'Filter this page').fill('QA Reader')
  await inspect(page, 'QA Reader')
  const edit = dialog(page, 'Edit user')
  await field(edit, 'Active').uncheck()
  await button(edit, 'Save user').click()
  await expect(page.getByText('Inactive', { exact: true })).toBeVisible()
  await open(page, 'Audit Logs')
  await field(page, 'Filter this page').fill('identity.')
  await expect(page.getByText(/identity\./).first()).toBeVisible()
  await page.getByRole('button', { name: /^View details for / }).first().click()
  await expect(dialog(page, 'Audit Logs')).toBeVisible()
})

test('upload a policy, index it and grant audited source access', async ({ page }) => {
  await signIn(page, 'MANAGER')
  await open(page, 'Documents')
  await fill(page, { 'Document key': 'QA-REVIEW', Title: 'Review schedule', Version: '1' })
  await choice(page, 'Sensitivity').selectOption('synthetic')
  await field(page, 'PDF or text file').setInputFiles({ name: 'review.txt', mimeType: 'text/plain',
    buffer: Buffer.from('Synthetic policy. Reconcile quarterly vendor statements before approval. Retain the signed checklist for each review.') })
  await send(page, page, 'Upload', '/documents')
  await field(page, 'Filter this page').fill('Review schedule')
  await inspect(page, 'Review schedule')
  const detail = dialog(page, 'Review schedule')
  await send(page, detail, 'Index document', '/index')
  await field(detail, 'auditor').check()
  await send(page, detail, 'Save access', '/access')
  await expect(detail.getByText('Access updated.')).toBeVisible()
  await page.keyboard.press('Escape')
  await inspect(page, 'Review schedule')
  await expect(detail.getByText('Indexing status: published')).toBeVisible()
  await expect(field(detail, 'auditor')).toBeChecked()
})

test('validate an actual CSV and retrieve quality, exceptions and lineage', async ({ page }) => {
  await signIn(page, 'MANAGER')
  await open(page, 'Data Quality')
  await field(page, 'CSV or XLSX file').setInputFiles('data/samples/invoices.csv')
  await send(page, page, 'Upload file', '/uploads')
  await field(page, 'Validation date').fill('2025-12-31')
  await send(page, page, 'Run validation', '/validations')
  for (const title of ['Data lineage', 'Validation history', 'Rejected records', 'Exception evidence', 'Quality score and results']) {
    const section = page.locator('section').filter({ has: page.getByRole('heading', { name: title, exact: true }) })
    await expect(section.locator('dl').first()).toBeVisible()
  }
  await expect(page.locator('main [role=alert]')).toHaveCount(0)
})

test('viewer preferences persist and protected routes stay unavailable on mobile', async ({ page }) => {
  await signIn(page, 'VIEWER')
  await open(page, 'Settings')
  await choice(page, 'Theme').selectOption('dark')
  await choice(page, 'Desktop sidebar').selectOption('collapsed')
  await page.reload()
  await expect(choice(page, 'Theme')).toHaveValue('dark')
  await expect(choice(page, 'Desktop sidebar')).toHaveValue('collapsed')
  await page.setViewportSize({ width: 390, height: 844 })
  for (const route of ['/users', '/audit-logs', '/copilot', '/documents', '/transactions']) {
    await page.goto(route)
    await expect(page.getByRole('heading', { name: /access denied|access restricted|not authorized/i })).toBeVisible()
  }
})

test('all reporting datasets download as CSV and XLSX through the browser', async ({ page }) => {
  await signIn(page, 'OPERATIONS')
  await open(page, 'Reports')
  const dataset = choice(page, 'Export dataset')
  await expect(dataset.getByRole('option')).toHaveCount(8)
  await field(page, 'Row offset').fill('10000')
  for (const kind of ['risks', 'transactions', 'control_results', 'control_violations', 'audit_findings',
    'remediation_actions', 'model_evaluations', 'data_quality']) {
    await dataset.selectOption(kind)
    await expect(field(page, 'Row offset')).toHaveValue('0')
    for (const format of ['csv', 'xlsx']) {
      await choice(page, 'Export format').selectOption(format)
      const response = page.waitForResponse(r => r.url().includes('/exports/' + kind + '.' + format))
      const pending = page.waitForEvent('download', { timeout: 8000 })
      // Space deliberate user clicks so Chrome doesn't discard a burst of blob downloads.
      await button(page, 'Download dataset').click({ delay: 200 })
      const result = await response
      expect(result.status(), kind + '.' + format).toBe(200)
      const file = await pending
      expect(file.suggestedFilename()).toBe('risklens-' + kind + '-0.' + format)
      const bytes = await readFile(await file.path())
      if (format === 'xlsx') expect(bytes.subarray(0, 4)).toEqual(Buffer.from([80, 75, 3, 4]))
      else expect(bytes.toString('utf8').split('\n')[0]).toContain(',')
    }
  }
})
