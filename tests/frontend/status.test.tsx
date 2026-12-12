import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { StatusPage } from '../../frontend/src/features/status'

function page() {
  return render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <StatusPage />
  </QueryClientProvider>)
}

test('shows pending then live API data', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: 'ok', service: 'risklens-api' }))))
  page()
  expect(screen.getByRole('status')).toHaveTextContent('Checking connection')
  expect(await screen.findByText('API connected')).toBeInTheDocument()
  expect(screen.getByText('risklens-api')).toBeInTheDocument()
})

test('reports outage without fabricated success', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('network')))
  page()
  expect(await screen.findByRole('alert')).toHaveTextContent('could not be reached')
  expect(screen.queryByText('API connected')).not.toBeInTheDocument()
})

test('allows a user to retry an unavailable connection', async () => {
  const fetcher = vi.fn().mockRejectedValueOnce(new Error('offline')).mockResolvedValue(
    new Response(JSON.stringify({ status: 'ok', service: 'risklens-api' })),
  )
  vi.stubGlobal('fetch', fetcher)
  page()
  await screen.findByRole('alert')
  fireEvent.click(screen.getByRole('button', { name: 'Check connection' }))
  expect(await screen.findByText('API connected')).toBeInTheDocument()
  expect(fetcher).toHaveBeenCalledTimes(2)
})
