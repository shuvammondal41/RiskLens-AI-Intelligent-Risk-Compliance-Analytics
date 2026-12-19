import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import { ModelActions } from '../../frontend/src/features/model-actions'
import { AnomalyDetail } from '../../frontend/src/features/anomaly-detail'
import { EvidenceSelect } from '../../frontend/src/features/audit-evidence'
import { getJson, sendJson } from '../../frontend/src/lib/api'

vi.mock('@/lib/workspace', () => ({
  useWorkspace: () => ({ user: { id: 'reviewer', role: 'auditor', permissions: [
    'POST /api/v1/model-governance/versions/{version_id}/actions',
    'POST /api/v1/anomalies/runs/{run_id}/invoices/{invoice_id}/reviews',
  ] } }),
}))
vi.mock('@/lib/api', () => ({ getJson: vi.fn(), sendJson: vi.fn() }))

beforeEach(() => vi.resetAllMocks())

function mount(element: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}>{element}</QueryClientProvider>)
  return userEvent.setup()
}

test('requires both evidence references to approve a model and preserves a stale revision error', async () => {
  const evaluation = '121860a9-9188-4e51-a23b-e8011c2b57e3'
  const drift = 'c038b691-7748-44dc-b7d2-87e538dbe189'
  vi.mocked(getJson).mockImplementation(async path => {
    if (path.endsWith('/card')) return { state: 'under_review', revision: 7 }
    if (path.endsWith('/evaluations')) return { items: [{ id: evaluation, evaluated_at: '2025-12-19', status: 'passed' }] }
    if (path.endsWith('/drift')) return { items: [{ id: drift, reported_at: '2025-12-20', status: 'stable' }] }
    throw new Error(path)
  })
  vi.mocked(sendJson).mockRejectedValue(new Error('Model revision has changed'))
  const user = mount(<ModelActions id="candidate" />)
  await user.selectOptions(await screen.findByRole('combobox', { name: 'Action' }), 'approve')
  await user.type(screen.getByRole('textbox'), 'Checked both records')
  const submit = screen.getByRole('button', { name: 'Record decision' })
  expect(submit).toBeDisabled()
  await user.selectOptions(screen.getByRole('combobox', { name: 'Evaluation evidence' }), evaluation)
  expect(submit).toBeDisabled()
  await user.selectOptions(screen.getByRole('combobox', { name: 'Drift evidence' }), drift)
  await user.click(submit)
  expect(await screen.findByText('Model revision has changed')).toBeVisible()
  expect(screen.queryByText('Decision recorded.')).not.toBeInTheDocument()
  expect(sendJson).toHaveBeenCalledWith('/api/v1/model-governance/versions/candidate/actions', 'POST', {
    revision: 7, action: 'approve', evaluation_id: evaluation, drift_id: drift, rationale: 'Checked both records',
  })
})

test('only a flagged invoice offers review and the new decision references the latest review', async () => {
  vi.mocked(getJson).mockImplementation(async path => {
    if (path.endsWith('/explanations')) return null
    if (path.endsWith('/reviews')) return [{ id: 'latest', decision: 'needs_information' }, { id: 'older', decision: 'dismissed' }]
    return { status: 'succeeded', result: { invoice_ids: ['flagged-id', 'clear-id'], scores: [0.95, 0.1], flagged: [true, false] } }
  })
  vi.mocked(sendJson).mockResolvedValue({ id: 'decision' })
  const user = mount(<AnomalyDetail id="run" model="candidate" close={vi.fn()} />)
  await user.click(await screen.findByRole('button', { name: 'flagged-id' }))
  expect(screen.queryByRole('button', { name: 'clear-id' })).not.toBeInTheDocument()
  await user.selectOptions(await screen.findByRole('combobox', { name: 'Decision' }), 'escalated_for_investigation')
  const submit = screen.getByRole('button', { name: 'Record review' })
  expect(submit).toBeDisabled()
  await user.type(screen.getByRole('textbox'), 'Inspect duplicate transfer')
  await user.click(submit)
  expect(await screen.findByText('Review recorded.')).toBeVisible()
  expect(sendJson).toHaveBeenCalledWith('/api/v1/anomalies/runs/run/invoices/flagged-id/reviews', 'POST', {
    previous_review_id: 'latest', decision: 'escalated_for_investigation', rationale: 'Inspect duplicate transfer',
  })
})

test('closure picker pages beyond 100 records and limits proof to the reviewer and purpose', async () => {
  const proof = { kind: 'attachment', metadata: { purpose: 'validation' }, title: 'Signed validation', uploaded_by: 'reviewer' }
  vi.mocked(getJson).mockResolvedValueOnce(Array.from({ length: 100 }, (_, id) => ({ ...proof, id, uploaded_by: 'other' })))
    .mockResolvedValueOnce([{ ...proof, id: 'wrong', metadata: { purpose: 'support' } }, { ...proof, id: 'right' }])
  const choose = vi.fn()
  const user = mount(<EvidenceSelect id="finding" purpose="validation" value="" onChange={choose} />)
  await user.click(await screen.findByRole('button', { name: 'Load more evidence' }))
  await screen.findByRole('option', { name: /Signed validation/ })
  expect(screen.getAllByRole('option')).toHaveLength(2)
  await user.selectOptions(screen.getByRole('combobox'), 'right')
  expect(choose).toHaveBeenCalledWith('right')
  expect(getJson).toHaveBeenLastCalledWith('/api/v1/audits/findings/finding/evidence?limit=100&offset=100', expect.anything())
})
