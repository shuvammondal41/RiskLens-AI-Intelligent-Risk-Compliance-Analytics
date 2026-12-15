import { useState, type ReactNode } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { CalendarDays, ClipboardCheck, Download, ListTree, RefreshCw, Timer, TriangleAlert } from 'lucide-react'
import { DatasetScope, PageHeader } from '@/components/shell/page'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/fields'
import { KpiCard } from '@/components/ui/metrics'
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states'
import { getJson } from '@/lib/api'
import { dateLabel, queryPath, type Dataset } from '@/lib/data'
import { notify } from '@/lib/toast'
import { useWorkspace } from '@/lib/workspace'
import { RegisterPreview } from '../register'
import { csvReport, matrix, timeline, trendPath, type Timeline } from './analytics'
import { Heatmap, MonthlyTable, TrendChart } from './charts'
import { ReportDownloads } from './downloads'

const titles = { '/': 'Executive Dashboard', '/reports': 'Reports', '/heatmap': 'Risk Heatmap' }
type Page = keyof typeof titles

function download(data: Timeline) {
  const blob = new Blob([csvReport(data)], { type: 'text/csv;charset=utf-8' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = 'risklens-trends-' + data.months.at(-1)?.month + '.csv'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  notify('Monthly risk report prepared as CSV')
}

function Analytics({ dataset, picker, page }: { dataset: Dataset; picker: ReactNode; page: Page }) {
  const { user } = useWorkspace()
  const [period, setPeriod] = useState(12)
  const [asOf, setAsOf] = useState(() => new Date().toISOString())
  const canExport = user.permissions.includes('GET /api/v1/reports/risk-trends/export')
  const report = useMutation({
    mutationFn: async () => timeline(await getJson(trendPath(dataset.id, asOf, period, 'export'))),
    gcTime: 0,
  })
  const trends = useQuery({
    queryKey: ['trends', user.id, dataset.id, period, asOf],
    enabled: page !== '/heatmap',
    queryFn: async ({ signal }) => timeline(await getJson(trendPath(dataset.id, asOf, period), signal)),
  })
  const heatmap = useQuery({
    queryKey: ['matrix', user.id, dataset.id, asOf],
    enabled: page !== '/reports',
    queryFn: async ({ signal }) => matrix(await getJson(queryPath('/api/v1/risks/heatmap', {
      dataset_id: dataset.id, as_of: asOf,
    }), signal)),
  })
  const history = trends.data
  const months = history?.months ?? []
  const legacy = history?.legacy_without_history_at_end ?? heatmap.data?.legacy_without_history
  const canReadRisks = user.permissions.includes('GET /api/v1/risks')
  const trendError = <ErrorState message={trends.error?.message ?? 'History unavailable.'} retry={() => void trends.refetch()} />
  const empty = <div className="panel"><EmptyState title="No risk history">No assessment history is available for this time period.</EmptyState></div>
  return <>
    <PageHeader title={titles[page]} actions={<>
      {page !== '/heatmap' && <Select icon={CalendarDays} aria-label="Reporting period" value={period} disabled={report.isPending}
        className="border-border text-body" onChange={event => setPeriod(Number(event.target.value))}>
        {[3, 6, 12, 24].map(n => <option key={n} value={n}>Last {n} months</option>)}
      </Select>}
      {page !== '/heatmap' && canExport && <Button disabled={!months.length || trends.isError || trends.isFetching || report.isPending}
        onClick={() => report.mutate(undefined, {
          onSuccess: download, onError: () => notify('Report export failed. Refresh the page and try again.', 'error'),
        })}>
        <Download />{report.isPending ? 'Preparing…' : <span>Export<span className="max-[375px]:sr-only">{page === '/' ? ' report' : ' CSV'}</span></span>}
      </Button>}
    </>}>
      <div className="-ml-2.5 flex flex-wrap items-center gap-x-1.5">
        {picker}<span className="ml-2.5 inline-flex items-center gap-1.5 text-caption xl:ml-0">
          <span aria-hidden className="mr-1 hidden size-[3px] rounded-full bg-muted-foreground xl:inline" />
          As of {dateLabel(asOf, true)}
          <Button variant="ghost" size="icon" aria-label="Refresh dashboard data" title="Refresh dashboard data"
            className="size-7 sm:size-7 [&>svg]:size-3.5" disabled={trends.isFetching || heatmap.isFetching || report.isPending}
            onClick={() => setAsOf(new Date().toISOString())}><RefreshCw /></Button>
        </span>
      </div>
    </PageHeader>
    {legacy !== undefined && legacy > 0 && <p role="status" className="rounded-md bg-warning-soft px-4 py-3 text-body text-warning">
      {legacy} legacy records without history are excluded from analytics.
    </p>}
    {page === '/' && !trends.isError && (trends.isPending ? <LoadingState label="Loading key indicators" /> : months.length > 0 &&
      <div className="grid grid-cols-2 gap-gutter md:grid-cols-4">
        <KpiCard title="Open risks" icon={ListTree} tone="blue" values={months.map(m => m.open_risks)} />
        <KpiCard title="Above appetite" icon={TriangleAlert} tone="red" values={months.map(m => m.above_appetite)} lowerIsBetter />
        <KpiCard title="Unscored or stale" icon={Timer} tone="amber" values={months.map(m => m.unscored_or_stale)} lowerIsBetter />
        <KpiCard title="Assessed risks" icon={ClipboardCheck} tone="green" values={months.map(m => m.scored)} />
      </div>)}
    {page === '/reports' && <><p className="text-muted-foreground">Monthly counts of nonclosed risks. The last month ends at the reporting time shown above.</p><ReportDownloads datasetId={dataset.id} /></>}
    <div className={page === '/' ? 'grid gap-gutter md:grid-cols-[minmax(0,1.55fr)_minmax(310px,1fr)]' : 'max-w-5xl'}>
      {page !== '/heatmap' && (trends.isError ? trendError : trends.isPending ? <LoadingState label="Loading risk trends" /> :
        months.length ? <TrendChart months={months} /> : empty)}
      {page !== '/reports' && (heatmap.isError ? <ErrorState message={heatmap.error.message} retry={() => void heatmap.refetch()} />
        : heatmap.isPending ? <LoadingState label="Loading heatmap" /> : <Heatmap data={heatmap.data} full={page === '/heatmap'} />)}
    </div>
    {page === '/' && canReadRisks ? <RegisterPreview dataset={dataset.id} asOf={asOf} /> :
      (page !== '/heatmap' && !trends.isError && months.length > 0 && <section className="panel overflow-hidden">
        <h2 className="p-panel">Monthly risk summary</h2><MonthlyTable months={months} />
      </section>)}
  </>
}

export default function Dashboard({ page }: { page: Page }) {
  return <DatasetScope title={titles[page]}>{(dataset, picker) =>
    <Analytics key={dataset.id} dataset={dataset} page={page} picker={picker} />}</DatasetScope>
}
