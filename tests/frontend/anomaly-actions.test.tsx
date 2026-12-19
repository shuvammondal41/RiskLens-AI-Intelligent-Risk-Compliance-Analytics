import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test, vi } from 'vitest'
import { AnomalyActions } from '../../frontend/src/features/anomaly-actions'
import { getJson, sendJson } from '../../frontend/src/lib/api'

vi.mock('@/lib/workspace', () => ({
  useWorkspace: () => ({ user: { id: 'operator', permissions: ['POST /api/v1/anomalies/score'] } }),
}))
vi.mock('@/lib/api', () => ({ getJson: vi.fn(), sendJson: vi.fn() }))

test('finds an approved version beyond the initial inventory page and queues the selected invoice', async () => {
  const user = userEvent.setup()
  const version = '9e96d2e9-4fdf-4eb7-990b-cada36cef568'
  const invoice = 'bb3e99cc-8afd-4073-b50f-6a792ea18112'
  vi.mocked(getJson).mockResolvedValueOnce({ items: [
    { model_name: 'Stale', version_id: 'old', legacy_status: 'approved', governance_state: 'under_review' },
  ], has_more: true }).mockResolvedValueOnce({ items: [
    { model_name: 'Reviewed', version: 2, version_id: version, legacy_status: 'approved', governance_state: 'approved' },
  ], has_more: false })
  vi.mocked(sendJson).mockResolvedValue({ status: 'queued' })
  render(<QueryClientProvider client={new QueryClient()}><AnomalyActions dataset="ledger" /></QueryClientProvider>)
  await user.click(await screen.findByRole('button', { name: 'Load more models' }))
  await screen.findByRole('option', { name: 'Reviewed · v2' })
  expect(screen.queryByText(/Stale/)).not.toBeInTheDocument()
  expect(getJson).toHaveBeenLastCalledWith('/api/v1/model-governance/models?limit=100&offset=1', expect.anything())
  await user.selectOptions(screen.getByRole('combobox'), version)
  await user.type(screen.getByLabelText('Invoice ID'), invoice)
  await user.click(screen.getByRole('button', { name: 'Request score' }))
  expect(await screen.findByRole('status')).toHaveTextContent('Scoring queued')
  expect(sendJson).toHaveBeenCalledWith('/api/v1/anomalies/score', 'POST', {
    dataset_id: 'ledger', invoice_id: invoice, model_version_id: version, explanations: true,
  })
})
