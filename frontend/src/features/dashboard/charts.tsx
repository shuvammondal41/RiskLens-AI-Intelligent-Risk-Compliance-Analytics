import { useId, useState, type KeyboardEvent } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, Table2 } from 'lucide-react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Button } from '@/components/ui/button'
import { Dialog } from '@/components/ui/overlay'
import { ChartPanel } from '@/components/ui/metrics'
import { DataTable } from '@/components/ui/data-table'
import { numberFormat } from '@/lib/data'
import { cn } from '@/lib/utils'
import { monthLabel, type Matrix, type Snapshot, type Cell } from './analytics'

export function MonthlyTable({ months }: { months: Snapshot[] }) {
  return <DataTable caption="Monthly risk counts" data={[...months].reverse()} getRowId={row => row.month}
    columns={[
      { header: 'Month', accessorKey: 'month', cell: ({ row }) => monthLabel(row.original.month, true) },
      { header: 'Open risks', accessorKey: 'open_risks' },
      { header: 'Above appetite', accessorKey: 'above_appetite' },
      { header: 'Unscored or stale', accessorKey: 'unscored_or_stale' },
      { header: 'Assessed', accessorKey: 'scored' },
    ]} />
}

export function TrendChart({ months }: { months: Snapshot[] }) {
  const [table, setTable] = useState(false)
  return <ChartPanel title="Risk trends" actions={<Button variant="ghost" size="sm" onClick={() => setTable(true)}><Table2 />View data</Button>}>
    <div className="mb-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-caption text-muted-foreground">
      <span className="inline-flex items-center gap-2"><span className="h-[3px] w-4 rounded-sm bg-[var(--chart-blue)]" />Open risks</span>
      <span className="inline-flex items-center gap-2"><span className="w-4 border-b-[3px] border-dashed border-[var(--chart-red)]" />Above appetite</span>
    </div>
    <div className="min-h-[216px] flex-1" aria-hidden>
      <ResponsiveContainer width="100%" height="100%" minHeight={216} minWidth={0}>
        <AreaChart data={months} margin={{ left: 0, right: 12, top: 6, bottom: 0 }} accessibilityLayer={false}>
          <CartesianGrid vertical={false} stroke="var(--gridline)" strokeDasharray="3 4" />
          <XAxis dataKey="month" tickFormatter={(v: string) => monthLabel(v, months.length > 12)} axisLine={false}
            minTickGap={14} tickLine={false} tickMargin={10} tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
          <YAxis width={37} allowDecimals={false} axisLine={false} tickLine={false} tickMargin={8}
            tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
          <Tooltip isAnimationActive={false} cursor={{ stroke: 'var(--input)' }}
            contentStyle={{ borderRadius: 8, border: '1px solid var(--border)', background: 'var(--card)', fontSize: 12 }}
            labelFormatter={label => monthLabel(String(label), true)} />
          <Area type="monotone" dataKey="open_risks" name="Open risks" stroke="var(--chart-blue)" fill="var(--chart-blue)"
            fillOpacity={0.08} isAnimationActive={false} strokeWidth={2.5} dot={months.length <= 12 ? { r: 2.6, fill: 'var(--card)', strokeWidth: 2 } : false} />
          <Area type="monotone" dataKey="above_appetite" name="Above appetite" stroke="var(--chart-red)" fill="none"
            strokeDasharray="5 4" strokeWidth={2.25} isAnimationActive={false} dot={months.length <= 12 ? { r: 2, fill: 'var(--card)', strokeWidth: 2 } : false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
    <Dialog title="Monthly risk counts" className="w-[min(94vw,48rem)]" open={table} onOpenChange={setTable}>
      <MonthlyTable months={months} />
    </Dialog>
  </ChartPanel>
}

// Visual guide to the inherent axes only. This never determines a risk's residual policy rating.
function band(cell: Cell) {
  const product = cell.likelihood * cell.impact
  if (product >= 15) return 'bg-[#ffced4] text-[#922238] dark:bg-[#742c40] dark:text-rose-100'
  if (product >= 10) return 'bg-[#ffddbe] text-[#8c3907] dark:bg-[#663821] dark:text-orange-100'
  if (product >= 5) return 'bg-[#ffebae] text-[#774d06] dark:bg-[#584420] dark:text-amber-100'
  return 'bg-[#c6f0de] text-[#126349] dark:bg-[#154d42] dark:text-emerald-100'
}

export function Heatmap({ data, full = false }: { data: Matrix; full?: boolean }) {
  const [selected, setSelected] = useState<Cell>()
  const [active, setActive] = useState(0)
  const help = useId()
  function move(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const column = index % 5
    const destinations: Record<string, number> = {
      ArrowUp: index - 5, ArrowDown: index + 5,
      ArrowLeft: column ? index - 1 : index, ArrowRight: column < 4 ? index + 1 : index,
      Home: event.ctrlKey ? 0 : index - column, End: event.ctrlKey ? 24 : index - column + 4,
    }
    if (!Object.hasOwn(destinations, event.key)) return
    event.preventDefault()
    const target = destinations[event.key]
    event.currentTarget.closest('[role="grid"]')?.querySelectorAll('button')[target]?.focus()
  }
  const impacts = [1, 2, 3, 4, 5]
  return <ChartPanel title={full ? 'Inherent risk matrix' : 'Risk heatmap'} actions={full
    ? <span className="text-caption text-muted-foreground">{numberFormat.format(data.unscored_or_stale)} unscored or stale</span>
    : <Button asChild variant="link" size="sm" className="px-0"><Link to="/heatmap">View heatmap<ArrowUpRight /></Link></Button>}>
    <div className={cn('flex flex-1 items-stretch gap-2 text-caption text-muted-foreground', full && 'min-h-72 sm:min-h-96')}>
      <span className="mb-8 flex rotate-180 items-center justify-center font-medium [writing-mode:vertical-rl]">Likelihood</span>
      <p id={help} className="sr-only">Use arrow keys to move between cells. Press Enter for concentration details.</p>
      <div role="grid" aria-label="Risk counts by likelihood and impact" aria-describedby={help} className="grid min-w-0 flex-1 grid-rows-[repeat(5,minmax(32px,1fr))_20px] gap-1.5">
        {[5, 4, 3, 2, 1].map((likelihood, row) => <div key={likelihood} role="row" className="grid grid-cols-[1rem_repeat(5,minmax(0,1fr))] gap-1.5">
          <span aria-hidden className="self-center text-center">{likelihood}</span>
          {impacts.map(impact => {
            const cell = data.cells.find(c => c.impact === impact && c.likelihood === likelihood)!
            const index = row * 5 + impact - 1
            return <div key={impact} role="gridcell"><button tabIndex={active === index ? 0 : -1}
              onFocus={() => setActive(index)} onKeyDown={event => move(event, index)}
              className={cn('relative size-full rounded font-semibold tabular-nums hover:underline focus-visible:z-10', band(cell), full && 'text-sm')}
              onClick={() => setSelected(cell)} aria-label={`Likelihood ${likelihood}, impact ${impact}, ${cell.count} risks, ${cell.above_appetite} above appetite`}>
              {cell.count}
            </button></div>
          })}
        </div>)}
        <div aria-hidden className="ml-[22px] grid grid-cols-5 gap-1.5 text-center">{impacts.map(impact => <span key={impact}>{impact}</span>)}</div>
      </div>
    </div>
    <div className="ml-12 text-center text-caption font-medium text-muted-foreground">Impact</div>
    {full && <p className="mt-5 border-t pt-4 text-body leading-6 text-muted-foreground">Each cell counts current assessments by likelihood and maximum impact. Select a cell to see how many exceed appetite. Colors illustrate inherent scores using bands of 1–4, 5–9, 10–14 and 15–25. Residual ratings depend on each assessment’s policy.</p>}
    <Dialog title="Risk concentration" open={!!selected} onOpenChange={open => { if (!open) setSelected(undefined) }}>
      {selected && <>
        <p className="text-muted-foreground">Likelihood {selected.likelihood} · Impact {selected.impact}</p>
        <dl className="mt-4 grid grid-cols-2 gap-4">
          <div><dt>Assessed risks</dt><dd className="mt-1 text-2xl font-semibold">{selected.count}</dd></div>
          <div><dt>Above appetite</dt><dd className="mt-1 text-2xl font-semibold text-danger">{selected.above_appetite}</dd></div>
        </dl>
      </>}
    </Dialog>
  </ChartPanel>
}
