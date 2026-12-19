export type ApiPath = `/api/v1/${string}`
export function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}
export function count(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0
}
export function queryPath(path: ApiPath, params: Record<string, string | number>): ApiPath {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) query.set(key, String(value))
  return query.size ? `${path}?${query}` : path
}
export const numberFormat = new Intl.NumberFormat('en-US')
/** Group integer digits only. Never coerce a financial string to a JS number. */
export function decimalLabel(value: string) {
  const [whole, fraction] = value.split('.')
  const grouped = whole.replace(/\B(?=(\d{3})+$)/g, ',')
  return fraction === undefined ? grouped : grouped + '.' + fraction
}
export function dateLabel(value: string, includeTime = false) {
  const date = new Date(value)
  if (Number.isNaN(date.valueOf())) return 'Date unavailable'
  return new Intl.DateTimeFormat('en-US', {
    month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC',
    ...(includeTime ? { hour: '2-digit', minute: '2-digit', hour12: false, timeZoneName: 'short' } : {}),
  }).format(date)
}
export function label(value: string) {
  const words = value.replaceAll('_', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

export interface Dataset { id: string; name: string; version: number; reporting_start?: string; reporting_end?: string }
export function decodeDatasets(value: unknown): Dataset[] {
  if (!Array.isArray(value) || !value.every(item => isObject(item) && typeof item.id === 'string' &&
      item.id && typeof item.name === 'string' && item.name && count(item.version) && item.version > 0 &&
      ((item.reporting_start === undefined && item.reporting_end === undefined) ||
       (typeof item.reporting_start === 'string' && typeof item.reporting_end === 'string' &&
        /^\d{4}-\d{2}-\d{2}$/.test(item.reporting_start) && /^\d{4}-\d{2}-\d{2}$/.test(item.reporting_end) &&
        item.reporting_start <= item.reporting_end && Number.isFinite(Date.parse(item.reporting_start)) && Number.isFinite(Date.parse(item.reporting_end)))))) {
    throw new Error('Invalid dataset list. Please try again.')
  }
  return value
}
