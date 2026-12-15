import { ArrowDownRight, ArrowUpRight, Minus, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { numberFormat } from '@/lib/data'
import { cn } from '@/lib/utils'

const palette = {
  blue: 'bg-accent-soft text-accent', red: 'bg-danger-soft text-danger',
  green: 'bg-success-soft text-success', amber: 'bg-warning-soft text-warning',
}

function Sparkline({ values, color }: { values: number[]; color: string }) {
  const min = Math.min(...values)
  const range = Math.max(...values) - min
  if (values.length < 2) return null
  const points = values.map((value, i) => {
    const x = 2 + (i / (values.length - 1)) * 80
    const y = range ? 28 - ((value - min) / range) * 24 : 16
    return x + ',' + y
  }).join(' ')
  return <svg viewBox="0 0 84 34" aria-hidden className="h-auto max-w-[36%] flex-1" style={{ color }}>
    <polygon points={'2,33 ' + points + ' 82,33'} fill="currentColor" opacity={0.08} />
    <polyline points={points} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
}

export function KpiCard({ title, icon: Icon, tone, values, lowerIsBetter = false }: {
  title: string; icon: LucideIcon; tone: keyof typeof palette; values: number[]; lowerIsBetter?: boolean
}) {
  const value = values.at(-1)
  const prior = values.at(-2)
  const delta = value === undefined || prior === undefined ? null : value - prior
  const Direction = delta === 0 ? Minus : delta && delta > 0 ? ArrowUpRight : ArrowDownRight
  return <section aria-label={title} className="panel flex min-w-0 flex-col justify-between p-4 xl:px-5">
    <div className="flex min-h-7 items-center justify-between gap-1">
      <h2 className="text-caption leading-4 font-medium tracking-normal text-muted-foreground xl:text-body">{title}</h2>
      <span className={cn('hidden size-7 shrink-0 place-items-center rounded-lg min-[380px]:grid xl:size-8', palette[tone])}><Icon aria-hidden size={17} /></span>
    </div>
    <div className="mt-1 flex items-end justify-between gap-1">
      <p className="text-kpi font-semibold tracking-[-0.035em] tabular-nums">{value === undefined ? '—' : numberFormat.format(value)}</p>
      <Sparkline values={values} color={`var(--chart-${tone})`} />
    </div>
    <p className="mt-2 flex flex-wrap items-center gap-x-1.5 text-caption text-muted-foreground">
      {delta === null ? 'No prior month' : <>
        <span className={cn('inline-flex items-center font-semibold tabular-nums', delta !== 0 && (lowerIsBetter ? (delta > 0 ? 'text-danger' : 'text-success') : 'text-accent'))}>
          <Direction aria-hidden size={15} />{delta > 0 ? '+' : ''}{numberFormat.format(delta)}
        </span>vs last month
      </>}
    </p>
  </section>
}

export function ChartPanel({ title, actions, children, className }: {
  title: string; actions?: ReactNode; children: ReactNode; className?: string
}) {
  return <section className={cn('panel flex flex-col p-panel', className)}>
    <div className="mb-4 flex min-h-7 flex-wrap items-center justify-between gap-2">
      <h2>{title}</h2>{actions}
    </div>
    {children}
  </section>
}
