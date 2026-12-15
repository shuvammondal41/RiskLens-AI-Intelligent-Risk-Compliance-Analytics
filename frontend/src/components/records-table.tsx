import { useState } from 'react'
import type { ColumnDef } from '@tanstack/react-table'
import { DataTable } from '@/components/ui/data-table'
import { Drawer } from '@/components/ui/overlay'
import { Status, type Tone } from '@/components/ui/status'
import { roleNames, type Role } from '@/lib/auth'
import { dateLabel, decimalLabel, label } from '@/lib/data'
import type { Catalog, Field, RecordRow } from '@/lib/catalog-data'

const statusTones: Record<string, Tone> = {
  low: 'success', medium: 'warning', high: 'high', critical: 'danger',
  open: 'info', mitigating: 'warning', approved: 'success', accepted: 'success', active: 'success',
  posted: 'info', pending: 'warning', queued: 'warning', published: 'success', completed: 'success',
  in_progress: 'info', failed: 'danger', denied: 'danger', success: 'success', failure: 'danger',
  under_review: 'warning', succeeded: 'success', rejected: 'danger', deprecated: 'warning',
}

function FieldValue({ field, row, full = false }: { field: Field; row: RecordRow; full?: boolean }) {
  const [key, , format] = field
  const value = row[key]
  if (value == null || value === '') return <span className="text-muted-foreground" aria-label="Unavailable">—</span>
  const text = String(value)
  switch (format) {
    case 'code': return <span className="font-mono text-caption font-semibold text-accent">{!full && text.length > 24 ? text.slice(0, 12) + '…' : text}</span>
    case 'time': case 'date': return <span className="tabular-nums sm:whitespace-nowrap">{dateLabel(text, format === 'time')}</span>
    case 'status': return <span className="inline-flex flex-wrap items-center gap-1.5">
      <Status tone={statusTones[text]}>{label(text)}</Status>
      {key === 'status' && row.escalated === true && <Status tone="danger">Escalated</Status>}
      {key === 'status' && row.overdue === true && <Status tone="danger">Overdue</Status>}
    </span>
    case 'active': return <Status tone={value === true ? 'success' : 'neutral'}>{value === true ? 'Active' : 'Inactive'}</Status>
    case 'progress': return <span className="tabular-nums">{text}%</span>
    case 'role': return Object.hasOwn(roleNames, text) ? roleNames[text as Role] : 'Unknown'
    case 'money': return <span className="tabular-nums">{row.currency} {decimalLabel(text)}</span>
    default: return typeof value === 'boolean' ? (value ? 'Yes' : 'No') : <span className={full ? 'whitespace-pre-line' : 'line-clamp-2'}>{text}</span>
  }
}

export function RecordsTable({ def, data, caption, sortable = true, onInspect }: {
  def: Catalog; data: RecordRow[]; caption: string; sortable?: boolean; onInspect?: (row: RecordRow) => void
}) {
  const [detailId, setDetailId] = useState<string>()
  const getId = (row: RecordRow) => String(row[def.id ?? 'id'])
  const selected = data.find(row => getId(row) === detailId)
  const columns: ColumnDef<RecordRow>[] = def.columns.map(field => ({
    accessorKey: field[0], header: field[1], enableSorting: sortable && field[2] !== 'money',
    cell: ({ row }) => <FieldValue field={field} row={row.original} />,
  }))
  return <>
    <DataTable data={data} columns={columns} caption={caption} getRowId={getId}
      inspect={{ label: row => 'View details for ' + row[def.columns[0][0]], open: row => onInspect ? onInspect(row) : setDetailId(getId(row)) }} />
    <Drawer title={caption} description="Record details" open={!!selected} onOpenChange={open => { if (!open) setDetailId(undefined) }}>
      {selected && <dl className="divide-y text-body">{[...def.columns, ...(def.details ?? [])].map(field =>
        <div key={field[0]} className="space-y-1.5 py-3 first:pt-0">
          <dt className="font-medium text-muted-foreground">{field[1]}</dt>
          <dd><FieldValue field={field} row={selected} full /></dd>
        </div>)}</dl>}
    </Drawer>
  </>
}
