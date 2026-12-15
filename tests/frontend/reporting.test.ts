import { describe, expect, test } from 'vitest'
import { csvReport, matrix, timeline, trendPath } from '../../frontend/src/features/dashboard/analytics'
import { decimalLabel, decodeDatasets } from '../../frontend/src/lib/data'
import { catalog, decodeRecords, listPath } from '../../frontend/src/lib/catalog-data'

const month = { month: '2026-02', as_of: '2026-02-23T12:34:00.000Z', open_risks: 17, scored: 12, unscored_or_stale: 5, above_appetite: 3 }
const history = { months: [month], legacy_without_history_at_end: 2 }
const cells = Array.from({ length: 25 }, (_, index) => ({
  likelihood: Math.floor(index / 5) + 1, impact: index % 5 + 1, count: index, above_appetite: 0,
}))
const heatmap = { cells, open_risks: 301, unscored_or_stale: 1, legacy_without_history: 0, basis: 'inherent_likelihood_and_max_impact' }

describe('risk reporting boundaries', () => {
  test('UTC period includes the partial current month and crosses calendar years', () => {
    const url = new URL(trendPath('id&scope=other', month.as_of, 6), 'https://example.invalid')
    expect(url.searchParams.get('dataset_id')).toBe('id&scope=other')
    expect(url.searchParams.has('scope')).toBe(false)
    expect(url.searchParams.get('start')).toBe('2025-09-01T00:00:00.000Z')
    expect(url.searchParams.get('end')).toBe(month.as_of)
  })
  test('empty history stays empty', () => {
    expect(timeline({ ...history, months: [] }).months).toEqual([])
  })
  test('an explicit download rechecks the same scope and dates through the audited route', () => {
    const path = trendPath('dataset', month.as_of, 12)
    expect(trendPath('dataset', month.as_of, 12, 'export')).toBe(
      path.replace('/risks/trends', '/reports/risk-trends/export'))
  })
  test.each([{ open_risks: 18 }, { above_appetite: 13 }, { scored: null }, { month: '=1+1' },
    { as_of: '2026-04-01' }, { as_of: '2026-02-30T00:00:00Z' }, { as_of: '2026-02-15T00:00:00' },
    { unscored_or_stale: -1 }, { scored: 12.4 }, { above_appetite: 'unknown' }])(
    'invalid history is not presented as zero or exported %o', change => {
      expect(() => timeline({ ...history, months: [{ ...month, ...change }] })).toThrow('incomplete')
    })
  test('duplicate months cannot drive comparisons', () => {
    expect(() => timeline({ ...history, months: [month, month] })).toThrow('inconsistent')
  })
  test('comparisons require consecutive UTC months, including Python microsecond cutoffs', () => {
    const previous = { ...month, month: '2025-12', as_of: '2025-12-31T23:59:59.999999+00:00' }
    const january = { ...month, month: '2026-01', as_of: '2026-01-31T23:59:59.999999+00:00' }
    expect(timeline({ ...history, months: [previous, january, month] }).months).toHaveLength(3)
    expect(() => timeline({ ...history, months: [previous, month] })).toThrow('inconsistent')
  })
  test('export includes only aggregate columns and a normalized UTC time', () => {
    const data = timeline({ ...history, months: [{ ...month, owner: '=1+1' }] })
    expect(csvReport(data).split('\r\n')[1]).toBe('2026-02,2026-02-23T12:34:00.000Z,17,12,5,3,2')
  })
  test('matrix preserves all 25 coordinates and stale count', () => {
    expect(matrix(heatmap).cells).toHaveLength(25)
    expect(matrix(heatmap).unscored_or_stale).toBe(1)
  })
  test.each([{ cells: cells.slice(1) }, { cells: [cells[1], ...cells.slice(1)] }, { open_risks: 0 },
    { cells: [{ ...cells[0], above_appetite: 1 }, ...cells.slice(1)] }])(
    'rejects incomplete, duplicate, and unreconciled cells', change => {
      expect(() => matrix({ ...heatmap, ...change })).toThrow('incomplete')
    })
})

describe('scoped lists', () => {
  test('dataset validation fails closed for an unexpected object', () => {
    expect(() => decodeDatasets([{}])).toThrow()
  })
  test('requires a selected scope and sends only bounded pagination and UTC date', () => {
    expect(() => listPath(catalog['/risks'], undefined, 0, '2026-01-02')).toThrow()
    expect(listPath(catalog['/remediation'], 'ledger', 25, '2026-01-02'))
      .toBe('/api/v1/audits/remediation?dataset_id=ledger&as_of=2026-01-02&limit=26&offset=25')
    expect(listPath(catalog['/controls'], undefined, 0, '2026-01-02')).toBe('/api/v1/controls')
  })
  test('drops extra fields and rejects duplicate identities', () => {
    const account = { id: 'a', display_name: 'Synthetic user', extra: 'unexpected' }
    expect(decodeRecords(catalog['/users'], [account])[0]).not.toHaveProperty('extra')
    expect(() => decodeRecords(catalog['/users'], [account, account])).toThrow()
  })
  test('preserves currency precision and refuses numeric amounts', () => {
    expect(decimalLabel('9999999999999999.1234')).toBe('9,999,999,999,999,999.1234')
    expect(decimalLabel('-12400.0100')).toBe('-12,400.0100')
    expect(() => decodeRecords(catalog['/transactions'], [{ id: 'a', invoice_number: 'INV', currency: 'USD', gross_amount: 1.0 }])).toThrow()
  })
})
