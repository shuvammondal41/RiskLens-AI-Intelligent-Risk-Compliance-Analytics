import { isObject, label } from '@/lib/data'

export function ObjectView({ value }: { value: unknown }) {
  if (value == null || value === '') return <span className="text-muted-foreground">Unavailable</span>
  if (Array.isArray(value)) return value.length ? <ul className="space-y-2">{value.map((item, i) =>
    <li key={i} className="rounded-md border p-2"><ObjectView value={item} /></li>)}</ul> :
    <span className="text-muted-foreground">No records</span>
  if (isObject(value)) return <dl className="space-y-2">{Object.entries(value).map(([key, item]) =>
    <div key={key} className="grid gap-1 border-b pb-2"><dt className="text-caption text-muted-foreground">{label(key)}</dt>
      <dd className="wrap-anywhere"><ObjectView value={item} /></dd></div>)}</dl>
  return <span>{typeof value === 'boolean' ? value ? 'Yes' : 'No' : String(value)}</span>
}
