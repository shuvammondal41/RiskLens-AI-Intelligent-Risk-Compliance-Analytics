import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, expect, test, vi } from 'vitest'
import { AppRoutes } from '../../frontend/src/app'
import { getSession, logout, signIn } from '../../frontend/src/lib/auth'

const calls: string[] = []
beforeEach(async () => {
  vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  vi.stubGlobal('scrollTo', vi.fn())
  vi.stubGlobal('fetch', vi.fn(async (input: string) => {
    calls.push(input)
    const url = new URL(input, 'http://localhost')
    if (url.pathname === '/api/v1/auth/logout') return new Response(null, { status: 204 })
    if (url.pathname === '/api/v1/auth/login') return Response.json({ access_token: 'fixture', expires_in: 300 })
    if (url.pathname === '/api/v1/auth/me') return Response.json({ id: 'user', role: 'admin', display_name: 'Tester',
      department_id: null, department_name: null, is_demo: true,
      permissions: ['GET /api/v1/auth/me', 'GET /api/v1/reports/datasets', 'GET /api/v1/transactions'] })
    if (url.pathname === '/api/v1/reports/datasets') return Response.json([{ id: 'dataset', name: 'Test dataset', version: 1 }])
    if (url.pathname === '/api/v1/transactions') {
      if (url.searchParams.get('search') === 'Paper & 10%_+' && calls.filter(path => path === input).length === 1) {
        return new Response(null, { status: 503 })
      }
      const rows = Array.from({ length: 30 }, (_, i) => ({ id: String(i), invoice_number: `INV-${i}`, vendor: i % 2 ? 'Paper' : 'Parts',
        invoice_date: '2026-01-01', due_date: '2026-01-31', gross_amount: '12.3400', currency: 'USD', status: 'posted' }))
      return Response.json(rows.filter(row => !url.searchParams.get('search') || row.vendor.toLowerCase().includes(url.searchParams.get('search')!.toLowerCase()))
        .slice(Number(url.searchParams.get('offset')), Number(url.searchParams.get('offset')) + Number(url.searchParams.get('limit'))))
    }
    if (url.pathname.startsWith('/api/v1/transactions/')) return Response.json({ id: '0', invoice_number: 'INV-0', vendor: 'Parts',
      gross_amount: '12.3400', currency: 'USD', status: 'posted', purchase_order: null, approvals: [], payments: [], risk_flags: [] })
    return new Response(null, { status: 404 })
  }))
  if (getSession().state === 'active') await logout()
  calls.length = 0
})

test('transactions search and pagination are executed on the server, and details load on demand', async () => {
  await signIn('synthetic@example.invalid', 'fixture')
  const query = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={query}><MemoryRouter initialEntries={['/transactions']}><AppRoutes /></MemoryRouter></QueryClientProvider>)
  const user = userEvent.setup()
  expect(await screen.findByText('INV-0', {}, { timeout: 3500 })).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: /^Next$/ }))
  expect(await screen.findByText('INV-25')).toBeInTheDocument()
  expect(calls.some(path => path.includes('offset=25'))).toBe(true)
  await user.type(screen.getByRole('searchbox', { name: 'Invoice or vendor' }), 'paper')
  await user.click(screen.getByRole('button', { name: /^Search$/ }))
  expect(await screen.findByText('INV-1')).toBeInTheDocument()
  expect(screen.queryByText('INV-0')).not.toBeInTheDocument()
  expect(calls.some(path => path.includes('search=paper'))).toBe(true)
  await user.click(screen.getByRole('button', { name: 'Clear' }))
  await user.click(await screen.findByRole('button', { name: 'View details for INV-0' }))
  expect(await screen.findByText('No purchase order linked.')).toBeInTheDocument()
  expect(calls.some(path => path.includes('/transactions/0?dataset_id=dataset'))).toBe(true)
})

test('an unavailable search retries the same encoded query without showing stale invoices', async () => {
  await signIn('synthetic@example.invalid', 'fixture')
  const query = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={query}><MemoryRouter initialEntries={['/transactions']}><AppRoutes /></MemoryRouter></QueryClientProvider>)
  const user = userEvent.setup()
  expect(await screen.findByText('INV-0')).toBeInTheDocument()
  await user.type(screen.getByRole('searchbox', { name: 'Invoice or vendor' }), 'Paper & 10%_+')
  await user.click(screen.getByRole('button', { name: /^Search$/ }))
  const retry = await screen.findByRole('button', { name: 'Try again' })
  expect(screen.queryByText('INV-0')).not.toBeInTheDocument()
  await user.click(retry)
  expect(await screen.findByText(/No transactions/i)).toBeInTheDocument()
  const requests = calls.filter(path => path.includes('search='))
  expect(requests).toHaveLength(2)
  expect(requests[0]).toBe(requests[1])
  expect(new URL(requests[1], 'http://localhost').searchParams.get('search')).toBe('Paper & 10%_+')
})
