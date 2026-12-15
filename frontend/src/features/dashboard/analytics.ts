import { count, isObject, queryPath } from '@/lib/data'

export interface Snapshot {
  month: string
  as_of: string
  open_risks: number
  scored: number
  unscored_or_stale: number
  above_appetite: number
}
export interface Timeline { months: Snapshot[]; legacy_without_history_at_end: number }
export interface Cell { likelihood: number; impact: number; count: number; above_appetite: number }
export interface Matrix { cells: Cell[]; open_risks: number; unscored_or_stale: number; legacy_without_history: number }

function validPoint(value: unknown): value is Snapshot {
  if (!isObject(value) || typeof value.month !== 'string' || !/^\d{4}-(0[1-9]|1[0-2])$/.test(value.month) ||
      typeof value.as_of !== 'string' || !value.as_of.startsWith(value.month + '-') ||
      !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)$/.test(value.as_of)) return false
  const cutoff = new Date(value.as_of)
  if (!Number.isFinite(cutoff.getTime()) || cutoff.toISOString().slice(0, 10) !== value.as_of.slice(0, 10)) return false
  return count(value.open_risks) && count(value.scored) && count(value.above_appetite) &&
    count(value.unscored_or_stale) && value.scored + value.unscored_or_stale === value.open_risks &&
    value.above_appetite <= value.scored
}
function consecutive(point: Snapshot, i: number, points: Snapshot[]) {
  if (!i) return true
  const previous = new Date(points[i - 1].month + '-01T00:00:00Z')
  previous.setUTCMonth(previous.getUTCMonth() + 1)
  return previous.toISOString().slice(0, 7) === point.month
}
export function timeline(value: unknown): Timeline {
  if (!isObject(value) || !count(value.legacy_without_history_at_end) || !Array.isArray(value.months) ||
      value.months.length > 36 || !value.months.every(validPoint) || !value.months.every(consecutive)) {
    throw new Error('Risk history is incomplete or inconsistent.')
  }
  return { months: value.months, legacy_without_history_at_end: value.legacy_without_history_at_end }
}

function validCell(cell: unknown): cell is Cell {
  return isObject(cell) && count(cell.likelihood) && cell.likelihood >= 1 && cell.likelihood <= 5 &&
    count(cell.impact) && cell.impact >= 1 && cell.impact <= 5 && count(cell.count) &&
    count(cell.above_appetite) && cell.above_appetite <= cell.count
}
export function matrix(value: unknown): Matrix {
  if (!isObject(value) || value.basis !== 'inherent_likelihood_and_max_impact' || !count(value.legacy_without_history) ||
      !count(value.open_risks) || !count(value.unscored_or_stale) || !Array.isArray(value.cells) ||
      value.cells.length !== 25 || !value.cells.every(validCell) ||
      new Set(value.cells.map(c => c.likelihood * 10 + c.impact)).size !== 25 ||
      value.cells.reduce((n, c) => n + c.count, 0) + value.unscored_or_stale !== value.open_risks) {
    throw new Error('The heatmap is incomplete or inconsistent.')
  }
  return { cells: value.cells, open_risks: value.open_risks, unscored_or_stale: value.unscored_or_stale,
    legacy_without_history: value.legacy_without_history }
}

export function trendPath(datasetId: string, end: string, period: number, purpose: 'view' | 'export' = 'view') {
  const date = new Date(end)
  const start = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() - period + 1, 1))
  const path = purpose === 'export' ? '/api/v1/reports/risk-trends/export' : '/api/v1/risks/trends'
  return queryPath(path, { dataset_id: datasetId, start: start.toISOString(), end })
}
export function monthLabel(month: string, year = false) {
  return new Intl.DateTimeFormat('en-US', { month: 'short', timeZone: 'UTC', ...(year && { year: 'numeric' }) })
    .format(new Date(month + '-01T00:00:00Z'))
}

// Only allow validated months, ISO instants and integer counts into this aggregate download.
export function csvReport(data: Timeline) {
  const { months, legacy_without_history_at_end: legacy } = timeline(data)
  const rows = months.map(row => [row.month, new Date(row.as_of).toISOString(), row.open_risks,
    row.scored, row.unscored_or_stale, row.above_appetite, legacy].join(','))
  return ['Month,As of UTC,Open risks,Assessed,Unscored or stale,Above appetite,Legacy excluded at end', ...rows].join('\r\n')
}
