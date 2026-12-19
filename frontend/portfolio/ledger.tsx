import { useState } from 'react'
import { Banknote, FileSearch, ReceiptText, ShieldAlert } from 'lucide-react'
import { ChartPanel } from '@/components/ui/metrics'
import { Input, Select } from '@/components/ui/fields'
import { Button } from '@/components/ui/button'
import { Drawer } from '@/components/ui/overlay'
import { DataTable } from '@/components/ui/data-table'
import { cells, invoices } from './snapshot.json'

const departments = [...new Set(cells.map((x) => x.dept))].sort((a, b) => a - b)
const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')
const count = (n: number) => n.toLocaleString('en-US')
const money = (n: number) =>
  (n / 10000).toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 4 })
const unit = (n: number) => 'D' + String(n).padStart(2, '0')
const sum = (rows: typeof cells, key: 'count' | 'gross' | 'missing') => rows.reduce((n, r) => n + r[key], 0)
function link(dept: number, month: number, missing = false) {
  return '/transactions?dept=' + dept + '&month=' + month + (missing ? '&status=missing' : '')
}
function Department({ value, set }: { value: number; set: (n: number) => void }) {
  return (
    <Select aria-label="Department" value={value} onChange={(e) => set(Number(e.target.value))}>
      <option value={0}>All departments</option>
      {departments.map((d) => (
        <option key={d} value={d}>
          Department {unit(d)}
        </option>
      ))}
    </Select>
  )
}

function Heatmap({ rows }: { rows: typeof cells }) {
  return (
    <ChartPanel
      title="Purchase order risk heatmap"
      actions={
        <span className="text-caption text-muted-foreground">Missing orders per department · 2025</span>
      }
    >
      <div className="heat">
        <span />
        {months.map((m, i) => (
          <span key={m} title={m}>
            {i + 1}
          </span>
        ))}
        {departments
          .filter((d) => rows.some((r) => r.dept === d))
          .map((d) => (
            <div className="contents" key={d}>
              <b>{unit(d)}</b>
              {rows
                .filter((r) => r.dept === d)
                .sort((a, b) => a.month - b.month)
                .map((r) => (
                  <a
                    key={r.month}
                    href={link(d, r.month, r.missing > 0)}
                    className={
                      r.missing === 0
                        ? 'bg-muted'
                        : r.missing <= 2
                          ? 'bg-amber-100 text-amber-900'
                          : r.missing <= 4
                            ? 'bg-orange-200 text-orange-950'
                            : 'bg-rose-700 text-white'
                    }
                    aria-label={
                      unit(d) + ' ' + months[r.month - 1] + ', ' + r.missing + ' missing orders. Open sample'
                    }
                  >
                    {r.missing}
                  </a>
                ))}
            </div>
          ))}
      </div>
      <p className="mt-4 text-caption text-muted-foreground">
        Months 1–12 · Gray 0, yellow 1–2, orange 3–4, red 5+. Select a cell to inspect sample records. Counts
        indicate review volume, not loss.
      </p>
    </ChartPanel>
  )
}

export function Dashboard() {
  const [dept, setDept] = useState(0)
  const [metric, setMetric] = useState<'gross' | 'missing' | 'count'>('gross')
  const [focus, setFocus] = useState<number>()
  const rows = cells.filter((r) => !dept || r.dept === dept)
  const total = sum(rows, 'count'),
    missing = sum(rows, 'missing')
  const values = months.map((_, i) =>
    sum(
      rows.filter((r) => r.month === i + 1),
      metric,
    ),
  )
  const peak = Math.max(...values)
  const selected = focus ?? values.indexOf(peak)
  const format = metric === 'gross' ? money : count
  const stats = [
    { name: 'Posted invoices', value: count(total), icon: ReceiptText },
    { name: 'Gross value · USD', value: money(sum(rows, 'gross')), icon: Banknote },
    { name: 'Missing orders · RC-003', value: count(missing), icon: FileSearch },
    { name: 'Missing order rate', value: ((missing / total) * 100).toFixed(2) + '%', icon: ShieldAlert },
  ]
  const ranks = departments
    .map((d) => ({
      d,
      n: sum(
        cells.filter((r) => r.dept === d),
        'missing',
      ),
    }))
    .sort((a, b) => b.n - a.n)
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1>Executive overview</h1>
        <Department value={dept} set={setDept} />
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map(({ name, value, icon: Icon }, i) => (
          <section key={name} className="panel p-panel">
            <div className="flex items-center justify-between gap-2 text-body font-medium text-muted-foreground">
              {name}
              <Icon size={18} className={i < 2 ? 'text-accent' : 'text-high'} />
            </div>
            <p className="mt-3 text-[clamp(1.25rem,1.8vw,1.65rem)] font-semibold tracking-tight tabular-nums">
              {value}
            </p>
          </section>
        ))}
      </div>
      <div className="grid gap-gutter lg:grid-cols-[1.75fr_1fr]">
        <ChartPanel
          title="Invoice activity"
          className="min-w-0"
          actions={
            <Select
              aria-label="Monthly measure"
              value={metric}
              onChange={(e) => setMetric(e.target.value as typeof metric)}
            >
              <option value="gross">Gross value · USD</option>
              <option value="count">Invoice count</option>
              <option value="missing">Missing orders</option>
            </Select>
          }
        >
          <p className="text-body text-muted-foreground" aria-live="polite">
            {focus === undefined ? 'Peak · ' : ''}
            {months[selected]} 2025 · <strong className="text-foreground">{format(values[selected])}</strong>
          </p>
          <div
            className="plot mt-2 flex h-52 items-end gap-1 text-[10px] text-muted-foreground sm:text-caption"
            onMouseLeave={() => setFocus(undefined)}
          >
            {values.map((n, i) => (
              <a
                className="column"
                key={i}
                href={link(dept, i + 1, metric === 'missing' && n > 0)}
                onFocus={() => setFocus(i)}
                onBlur={() => setFocus(undefined)}
                onMouseEnter={() => setFocus(i)}
                aria-label={months[i] + ' ' + format(n) + '. Explore sample'}
              >
                <i style={{ height: (peak ? (n / peak) * 86 : 0) + '%' }} />
                {months[i]}
              </a>
            ))}
          </div>
          <p className="mt-4 text-caption text-muted-foreground">
            Select a month to explore sample invoices.
          </p>
        </ChartPanel>
        <ChartPanel
          title="Missing orders by department"
          actions={<span className="text-caption text-muted-foreground">All departments</span>}
        >
          {ranks.map(({ d, n }) => (
            <button
              key={d}
              aria-pressed={dept === d}
              onClick={() => setDept(dept === d ? 0 : d)}
              className="group flex flex-1 items-center gap-3 rounded py-1 text-caption font-medium hover:bg-muted aria-pressed:bg-accent-soft"
            >
              {unit(d)}
              <span className="grow rounded bg-muted">
                <span
                  className={'block h-2 rounded ' + (dept === d ? 'bg-accent' : 'bg-teal-600')}
                  style={{ width: (n / ranks[0].n) * 100 + '%' }}
                />
              </span>
              <span className="w-6 tabular-nums">{n}</span>
            </button>
          ))}
        </ChartPanel>
      </div>
      <Heatmap rows={rows} />
    </>
  )
}

type Invoice = (typeof invoices)[number]
function evidence(row: Invoice) {
  return [
    ['Posted', row.day],
    ['Department', unit(row.dept)],
    ['Vendor alias', 'V' + row.vendor],
    ['Gross invoice', money(row.gross)],
    ['Purchase order', row.order === null ? 'Missing · RC-003' : money(row.order)],
    ['Receipt dates', row.receipts.join(', ')],
    ['Invoice decisions', row.approvals.join(', ')],
    ['Payment allocations', row.allocations.map(money).join(' + ')],
  ]
}
export function Transactions() {
  const params = new URLSearchParams(location.search)
  const [dept, setDept] = useState(Number(params.get('dept')) || 0)
  const [month, setMonth] = useState(Number(params.get('month')) || 0)
  const [query, setQuery] = useState('')
  const [missing, setMissing] = useState(params.get('status') === 'missing')
  const [row, inspect] = useState<Invoice>()
  const rows = invoices.filter(
    (r) =>
      (!dept || dept === r.dept) &&
      (!month || month === r.month) &&
      (!missing || r.order === null) &&
      (r.ref + ' V' + r.vendor).includes(query.toUpperCase().trim()),
  )
  return (
    <>
      <h1>Transaction explorer</h1>
      <p>
        Showing {count(rows.length)} of {invoices.length} sampled invoices · One example per available
        department, month and order-link state. All amounts in USD.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <Input
          type="search"
          className="sm:w-56"
          placeholder="Invoice or vendor alias"
          aria-label="Search invoices"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <Department value={dept} set={setDept} />
        <Select aria-label="Month" value={month} onChange={(e) => setMonth(Number(e.target.value))}>
          <option value={0}>Full year</option>
          {months.map((m, i) => (
            <option key={m} value={i + 1}>
              {m}
            </option>
          ))}
        </Select>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={missing} onChange={(e) => setMissing(e.target.checked)} />
          Missing order
        </label>
        <Button variant="outline" asChild>
          <a href="/transactions">Reset</a>
        </Button>
      </div>
      <div className="panel overflow-hidden">
        {rows.length ? (
          <DataTable
            data={rows}
            getRowId={(r) => r.ref}
            caption="Sample invoices"
            inspect={{ label: (r) => 'Inspect ' + r.ref, open: inspect }}
            columns={[
              { header: 'Invoice', accessorKey: 'ref' },
              { header: 'Date', accessorKey: 'day' },
              { header: 'Department', accessorKey: 'dept', cell: ({ row: r }) => unit(r.original.dept) },
              { header: 'Vendor', accessorKey: 'vendor', cell: ({ row: r }) => 'V' + r.original.vendor },
              { header: 'Gross', accessorKey: 'gross', cell: ({ row: r }) => money(r.original.gross) },
              {
                header: 'Order link',
                accessorFn: (r) => (r.order === null ? 'Missing' : 'Linked'),
                cell: ({ getValue }) => (
                  <span className={getValue() === 'Missing' ? 'text-high' : 'text-success'}>
                    {String(getValue())}
                  </span>
                ),
              },
            ]}
          />
        ) : (
          <p className="p-6">No matching sample invoices.</p>
        )}
      </div>
      <Drawer
        title={'Evidence · ' + (row?.ref ?? '')}
        open={!!row}
        onOpenChange={(open) => {
          if (!open) inspect(undefined)
        }}
      >
        {row && (
          <dl>
            {evidence(row).map(([k, v]) => (
              <div key={k} className="border-b py-3">
                <dt className="text-caption text-muted-foreground">{k}</dt>
                <dd className="font-medium">{v || 'No linked records'}</dd>
              </div>
            ))}
          </dl>
        )}
      </Drawer>
    </>
  )
}
