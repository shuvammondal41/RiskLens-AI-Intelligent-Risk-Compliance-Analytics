import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, expect, test, vi } from 'vitest'
import { AppRoutes } from '../../frontend/src/app'
import { PageBoundary } from '../../frontend/src/components/ui/states'
import { getSession, logout, signIn, type Role } from '../../frontend/src/lib/auth'

let role: Role
let denied: boolean
let datasetReady: boolean
let trendCount: number | undefined
const calls: string[] = []
const requests: string[] = []
const grants = ['GET /api/v1/auth/me', 'GET /api/v1/reports/datasets', 'GET /api/v1/reports/executive', 'GET /api/v1/risks/trends', 'GET /api/v1/risks/heatmap']

beforeEach(async () => {
  denied = false
  trendCount = 3
  datasetReady = false
  role = 'admin'
  vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({
    matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn(),
  }))
  vi.stubGlobal('scrollTo', vi.fn())
  vi.stubGlobal('fetch', vi.fn(async (input: string) => {
    const path = input.split('?')[0].substring('/api/v1'.length)
    calls.push(path)
    requests.push(input)
    if (path === '/auth/logout') return new Response(null, { status: 204 })
    if (path === '/auth/login') return Response.json({ access_token: 'ui-fixture', expires_in: 300 })
    if (path === '/health') return Response.json({ service: 'risklens-api', status: 'ok' })
    if (path === '/auth/me') return Response.json({
      id: 'a', display_name: 'Synthetic Tester', role, department_id: role === 'admin' ? null : 'a',
      department_name: null, is_demo: true, permissions: role === 'admin' ? [...grants, 'GET /api/v1/users'] : grants,
    })
    if (path === '/users' && !denied) return Response.json([
      { id: 'a', display_name: 'Alpha Tester', is_active: true, email_masked: '***@example.invalid', is_demo: true },
      { id: 'b', display_name: 'Beta Tester', is_active: false, email_masked: '***@example.invalid', is_demo: false },
    ])
    if (path === '/reports/datasets') return Response.json(datasetReady ? [{ id: 'dataset', name: 'Synthetic data', version: 1 }] : [])
    if (path === '/reports/executive') return Response.json({
      risk_indicators: [{ code: 'RC-003', rule: 'RC-003', label: 'Missing order rate', evaluated: 3, exceptions: 1, percent: '33.33' }],
      metrics: { total_financial_transactions: 3, total_transaction_value: { USD: '0.3000' },
        flagged_transactions: null, model_precision: null },
      departments: [{ id: 'department-a', name: 'Finance' }], transaction_trend: [{ month: '2026-12', currency: 'USD', count: trendCount, value: '0.3000' }],
      exposure_trend: [], severity_distribution: { low: 1 }, risk_categories: { Procurement: 1 },
      department_comparison: [], control_effectiveness: null, recent_findings: [], overdue_remediation: [],
      model_performance: { precision: null, recall: null },
      heatmap: { basis: 'inherent_likelihood_and_max_impact', open_risks: 1, unscored_or_stale: 0,
        legacy_without_history: 0, cells: Array.from({ length: 25 }, (_, i) => ({
          likelihood: Math.floor(i / 5) + 1, impact: i % 5 + 1, count: i === 0 ? 1 : 0,
          above_appetite: 0,
        })) },
    })
    return new Response(null, { status: 401 })
  }))
  if (getSession().state === 'active') await logout()
  calls.length = 0
  requests.length = 0
})

function mount(path: string) {
  const query = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 60_000 } } })
  render(<QueryClientProvider client={query}><MemoryRouter initialEntries={[path]}><AppRoutes /></MemoryRouter></QueryClientProvider>)
  return userEvent.setup()
}

test('guest cannot load a deep link and is sent back to the authorized page after login', async () => {
  const user = mount('/users')
  expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
  expect(calls).not.toContain('/users')
  await user.type(screen.getByLabelText('Work email'), 'ui@example.invalid')
  await user.type(screen.getByLabelText('Password'), 'fixture value')
  await user.click(screen.getByRole('button', { name: 'Show password' }))
  expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text')
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(await screen.findByText('Alpha Tester', {}, { timeout: 3500 })).toBeInTheDocument()
  expect(calls.indexOf('/auth/me')).toBeLessThan(calls.indexOf('/users'))
})

test('protected deep link and search both deny ungranted routes without fetching them', async () => {
  role = 'viewer'
  await signIn('viewer@example.invalid', 'fixture')
  const user = mount('/users')
  expect(await screen.findByRole('heading', { name: 'Access restricted', level: 1 })).toBeInTheDocument()
  expect(screen.getByRole('navigation', { name: 'Breadcrumbs' })).toHaveTextContent('Access restricted')
  expect(document.title).toBe('Access restricted | RiskLens AI')
  expect(screen.queryByRole('link', { name: 'Users' })).not.toBeInTheDocument()
  await user.keyboard('{Control>}k{/Control}')
  const search = await screen.findByRole('combobox', { name: 'Search pages' })
  expect(search).toHaveFocus()
  await user.type(search, 'users')
  expect(screen.getByText('No matching pages')).toBeInTheDocument()
  await user.clear(search)
  await user.type(search, 'settings{Enter}')
  expect(await screen.findByText('Workspace preferences')).toBeInTheDocument()
  expect(calls).not.toContain('/users')
})

test('account changes, expiry and filtered rows never leave private data visible', async () => {
  await signIn('admin@example.invalid', 'fixture')
  const user = mount('/users')
  await screen.findByText('Alpha Tester')
  const filter = screen.getByRole('searchbox')
  await user.type(filter, 'beta')
  expect(screen.queryByText('Alpha Tester')).not.toBeInTheDocument()
  const details = screen.getByRole('button', { name: 'View details for Beta Tester' })
  await user.click(details)
  expect(within(await screen.findByRole('dialog')).getByRole('checkbox', { name: 'Active' })).not.toBeChecked()
  await user.keyboard('{Escape}')
  await waitFor(() => expect(details).toHaveFocus())
  denied = true
  await user.click(screen.getByRole('button', { name: 'Refresh' }))
  expect(await screen.findByText('Session expired')).toBeInTheDocument()
  expect(screen.queryByText('Beta Tester')).not.toBeInTheDocument()
  expect(screen.queryByRole('navigation', { name: 'Main navigation' })).not.toBeInTheDocument()
})

test('sidebar, theme and account menu are usable with an empty reporting scope', async () => {
  role = 'viewer'
  await signIn('viewer@example.invalid', 'fixture')
  const user = mount('/')
  expect(await screen.findByText('No available datasets', {}, { timeout: 3000 })).toBeInTheDocument()
  expect(calls).not.toContain('/risks/trends')
  await user.click(screen.getByRole('button', { name: 'Collapse sidebar' }))
  expect(screen.getByRole('button', { name: 'Expand sidebar' })).toHaveAttribute('aria-expanded', 'false')
  await user.click(screen.getByRole('button', { name: 'Switch to dark theme' }))
  expect(document.documentElement).toHaveClass('dark')
  await user.click(screen.getByRole('button', { name: /Account menu/ }))
  await user.click(await screen.findByRole('menuitem', { name: 'Sign out' }))
  expect(await screen.findByText('You’ve signed out.')).toBeInTheDocument()
  expect(calls).toContain('/auth/logout')
})

test('closing the profile returns keyboard focus to the account trigger', async () => {
  await signIn('admin@example.invalid', 'fixture')
  const user = mount('/settings')
  await screen.findByText('Workspace preferences')
  // Wait for route focus before moving to the account menu with the keyboard.
  await waitFor(() => expect(screen.getByRole('main')).toHaveFocus())
  const account = screen.getByRole('button', { name: /Account menu/ })
  account.focus()
  await user.keyboard('{Enter}')
  await waitFor(() => expect(screen.getByRole('menuitem', { name: 'My profile' })).toHaveFocus())
  await user.keyboard('{Enter}')
  expect(await screen.findByRole('dialog', { name: 'My profile' })).toHaveTextContent('Synthetic Tester')
  await user.keyboard('{Escape}')
  await waitFor(() => expect(account).toHaveFocus())
})

test('a failed feature keeps error details private and navigation to another page recovers', () => {
  function FailedPage(): never { throw new Error('private server details') }
  const view = render(<PageBoundary key="broken"><FailedPage /></PageBoundary>, { onCaughtError: () => undefined })
  expect(screen.getByRole('alert')).toHaveTextContent('Page unavailable')
  expect(screen.queryByText(/private server details/)).not.toBeInTheDocument()
  view.rerender(<PageBoundary key="healthy"><h1>Settings</h1></PageBoundary>)
  expect(screen.getByRole('heading', { name: 'Settings' })).toBeVisible()
})

test('executive metrics use the scoped API and distinguish missing values', async () => {
  datasetReady = true
  await signIn('admin@example.invalid', 'fixture')
  mount('/')
  expect(await screen.findByRole('heading', { name: 'Executive Dashboard' })).toBeVisible()
  expect(await screen.findByText('USD 0.3000')).toBeVisible()
  expect(screen.getByText('Financial transactions').parentElement).toHaveTextContent('3')
  expect(screen.getAllByText('Unavailable').length).toBeGreaterThan(0)
  expect(calls).toContain('/reports/executive')
})

test('missing transaction counts leave a gap instead of inventing a zero', async () => {
  datasetReady = true
  trendCount = undefined
  await signIn('admin@example.invalid', 'fixture')
  mount('/')
  expect(await screen.findByText('2026-12: Unavailable')).toBeInTheDocument()
  expect(screen.queryByText('2026-12: 0')).toBeNull()
})

test('executive date and department filters are sent to the backend', async () => {
  datasetReady = true
  await signIn('admin@example.invalid', 'fixture')
  const user = mount('/')
  await screen.findByText('USD 0.3000')
  await user.selectOptions(screen.getByLabelText('Department'), 'department-a')
  await waitFor(() => expect(requests.some(url => url.includes('/reports/executive?') && url.includes('department_id=department-a'))).toBe(true))
  fireEvent.change(screen.getByLabelText('Start date'), { target: { value: '2026-01-01' } })
  await waitFor(() => expect(requests.some(url => url.includes('start=2026-01-01') && url.includes('department_id=department-a'))).toBe(true))
})

test('executive indicators show the server rate and evaluated population', async () => {
  datasetReady = true
  await signIn('admin@example.invalid', 'fixture')
  mount('/')
  expect(await screen.findByText('33.33% (1 / 3)')).toBeInTheDocument()
  expect(screen.getByText('Missing order rate · RC-003')).toBeInTheDocument()
})
