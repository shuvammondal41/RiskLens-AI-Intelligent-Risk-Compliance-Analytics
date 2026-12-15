import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import { Heatmap } from '../../frontend/src/features/dashboard/charts'

const heatmap = {
  open_risks: 5, unscored_or_stale: 2, legacy_without_history: 0,
  cells: Array.from({ length: 25 }, (_, i) => ({
    likelihood: Math.floor(i / 5) + 1, impact: (i % 5) + 1,
    count: i === 16 ? 3 : 0, above_appetite: i === 16 ? 1 : 0,
  })),
}

test('grid has one tab stop, arrow navigation, explicit counts and keyboard detail return', async () => {
  const user = userEvent.setup()
  render(<Heatmap data={heatmap} full />)
  expect(screen.getAllByRole('gridcell')).toHaveLength(25)
  expect(screen.getByRole('grid').querySelectorAll('[tabindex="0"]')).toHaveLength(1)
  await user.tab()
  expect(screen.getByRole('button', { name: /^Likelihood 5, impact 1,/ })).toHaveFocus()
  await user.keyboard('{ArrowLeft}{ArrowUp}{ArrowRight}{ArrowDown}')
  const active = screen.getByRole('button', { name: 'Likelihood 4, impact 2, 3 risks, 1 above appetite' })
  expect(active).toHaveFocus()
  await user.keyboard('{Enter}')
  expect(await screen.findByRole('dialog')).toHaveTextContent('Assessed risks3Above appetite1')
  await user.keyboard('{Escape}')
  await waitFor(() => expect(active).toHaveFocus())
  await user.keyboard('{End}{ArrowRight}')
  expect(screen.getByRole('button', { name: /^Likelihood 4, impact 5,/ })).toHaveFocus()
  await user.keyboard('{Control>}{End}{/Control}{ArrowDown}')
  expect(screen.getByRole('button', { name: /^Likelihood 1, impact 5,/ })).toHaveFocus()
})
