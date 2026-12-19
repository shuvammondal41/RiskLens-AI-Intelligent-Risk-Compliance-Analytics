import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import { FeatureEvidence, HoldoutMetrics } from '../../frontend/src/features/anomaly-evidence'

const evidence = {
  invoice_ids: ['invoice-a', 'invoice-b'],
  explanations: { features: ['log_amount', 'vendor_age_days'], method: 'tree_shap', output_units: 'raw_margin',
    contributions: [[0.15, -0.5], [0.9, 0.1]] },
}

test('preserves feature alignment, direction and units across scored invoices', async () => {
  const user = userEvent.setup()
  render(<FeatureEvidence payload={evidence} />)
  expect(screen.getByText('Tree SHAP · Raw margin')).toBeInTheDocument()
  expect(within(screen.getAllByRole('row')[1]).getByText('Vendor age days')).toBeInTheDocument()
  expect(screen.getByText('-0.5')).toBeInTheDocument()
  await user.selectOptions(screen.getByLabelText('Explained invoice'), 'invoice-b')
  expect(within(screen.getAllByRole('row')[1]).getByText('Log amount')).toBeInTheDocument()
  expect(screen.getByText('+0.9')).toBeInTheDocument()
  expect(screen.queryByText('-0.5')).not.toBeInTheDocument()
})

test('declines to attribute values to the wrong invoice when the evidence is incomplete', () => {
  render(<FeatureEvidence payload={{ ...evidence, invoice_ids: ['only'] }} />)
  expect(screen.getByRole('alert')).toHaveTextContent('do not match')
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})

test('never substitutes a validation result or hyperparameter for a missing holdout', () => {
  render(<HoldoutMetrics payload={{ metrics: { model: { threshold: 0.5, validation: { precision: 1 } } } }} />)
  expect(screen.getByText('Held-out evaluation unavailable.')).toBeInTheDocument()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})
