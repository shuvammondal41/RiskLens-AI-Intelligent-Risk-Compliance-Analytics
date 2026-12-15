import { useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DatasetScope, PageHeader } from '@/components/shell/page'
import { ChartPanel } from '@/components/ui/metrics'
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states'
import { Button } from '@/components/ui/button'
import { Input, Select } from '@/components/ui/fields'
import { getJson } from '@/lib/api'
import { queryPath, type Dataset } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'
import { destinations, permitted } from '@/lib/navigation'
import { Heatmap } from './charts'
import { matrix } from './analytics'

type Metric = number | string | Record<string, string> | null
interface ExecutiveData {
  metrics: Record<string, Metric>
  transaction_trend: { month: string; currency: string; count: number; value: string }[]
  exposure_trend: { month: string; currency: string; value: string }[]
  severity_distribution: Record<string, number>
  risk_categories: Record<string, number>
  department_comparison: { department: string; count: number; critical: number }[]
  control_effectiveness: { passed: number; failed: number } | null
  recent_findings: { id: string; title: string; severity: string; status: string }[]
  overdue_remediation: { id: string; description: string; due_date: string }[]
  model_performance: { precision: string | number | null; recall: string | number | null }
  departments: { id: string; name: string }[]
  heatmap: unknown
}
const labels: [string, string, string][] = [
  ['total_financial_transactions', 'Financial transactions', '/transactions'],
  ['total_transaction_value', 'Transaction value', '/transactions'],
  ['flagged_transactions', 'Flagged transactions', '/controls'],
  ['high_risk_transactions', 'High-risk transactions', '/controls'],
  ['estimated_financial_exposure', 'Potential exposure', '/controls'],
  ['control_pass_rate', 'Control pass rate', '/controls'],
  ['control_failure_rate', 'Control failure rate', '/controls'],
  ['open_audit_findings', 'Open findings', '/audits'],
  ['overdue_remediation_actions', 'Overdue actions', '/remediation'],
  ['average_residual_risk_score', 'Average residual score', '/risks'],
  ['critical_risks', 'Critical risks', '/risks'],
  ['data_quality_score', 'Data quality score', '/data-quality'],
  ['model_precision', 'Model precision', '/ai-governance'],
  ['model_recall', 'Model recall', '/ai-governance'],
  ['compliance_assessment_coverage', 'Assessment coverage', '/risks'],
]
function display(value: Metric): string {
  if (value === null || value === undefined) return 'Unavailable'
  if (typeof value === 'object') {
    const entries = Object.entries(value)
    return entries.length ? entries.map(([currency, amount]) => currency + ' ' + amount).join(' · ') : 'Unavailable'
  }
  return String(value)
}
function Panel({ title, children, path }: { title: string; children: ReactNode; path?: string }) {
  const { user } = useWorkspace()
  const canOpen = path && destinations.some(item => item.path === path && permitted(user, item))
  return <ChartPanel title={title} actions={canOpen ? <Button asChild variant="link" size="sm"><Link to={path}>View records</Link></Button> : undefined}>{children}</ChartPanel>
}
function Trend({ title, rows, field, path }: { title: string; rows: { month: string; currency: string; count?: number; value: string }[]; field: 'count' | 'value'; path: string }) {
  const currencies = [...new Set(rows.map(row => row.currency))]
  return <Panel title={title} path={path}>{rows.length ? <div className="space-y-3">{currencies.map(currency => {
    const series = rows.filter(row => row.currency === currency).map(row => ({ month: row.month, value: field === 'count' ? row.count ?? 0 : Number(row.value) }))
    return <div key={currency}>
      <p className="text-caption font-medium">{currency}</p>
      <p className="sr-only">{series.map(row => `${row.month}: ${row.value}`).join(', ')}</p>
      <div aria-hidden className="h-40"><ResponsiveContainer width="100%" height="100%"><LineChart data={series} accessibilityLayer={false}>
        <CartesianGrid stroke="var(--gridline)" vertical={false} /><XAxis dataKey="month" /><YAxis width={58} /><Tooltip />
        <Line dataKey="value" type="monotone" stroke="var(--chart-blue)" strokeWidth={2} dot={false} />
      </LineChart></ResponsiveContainer></div>
    </div>
  })}</div> : <EmptyState title={field === 'count' ? 'No transactions in range' : 'No exposure estimate available'} />}</Panel>
}
function Distribution({ title, values, path }: { title: string; values: Record<string, number>; path: string }) {
  const data = Object.entries(values).map(([name, count]) => ({ name, count }))
  return <Panel title={title} path={path}>{data.length ? <>
    <p className="sr-only">{data.map(row => row.name + ' ' + row.count).join(', ')}</p>
    <div aria-hidden className="h-48"><ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} layout="vertical" accessibilityLayer={false}><CartesianGrid horizontal={false} stroke="var(--gridline)" />
        <XAxis type="number" allowDecimals={false} /><YAxis dataKey="name" type="category" width={95} />
        <Tooltip /><Bar dataKey="count" fill="var(--chart-blue)" /></BarChart>
    </ResponsiveContainer></div></> : <EmptyState title="No records in range" />}</Panel>
}
function Content({ dataset, picker }: { dataset: Dataset; picker: ReactNode }) {
  const { user } = useWorkspace()
  const [end, setEnd] = useState(() => new Date().toISOString().slice(0, 10))
  const [start, setStart] = useState(() => { const day = new Date(); day.setUTCMonth(day.getUTCMonth() - 12); return day.toISOString().slice(0, 10) })
  const [department, setDepartment] = useState('')
  const canOpen = (path: string) => destinations.some(item => item.path === path && permitted(user, item))
  const validDates = Boolean(start && end && start <= end && end <= new Date().toISOString().slice(0, 10))
  const params = queryPath('/api/v1/reports/executive', { dataset_id: dataset.id, start, end, ...(department ? { department_id: department } : {}) })
  const allDepartments = useQuery({
    queryKey: ['executive', user.id, dataset.id, start, end, ''],
    enabled: user.role === 'admin' && validDates,
    queryFn: async ({ signal }) => await getJson(queryPath('/api/v1/reports/executive',
      { dataset_id: dataset.id, start, end }), signal) as ExecutiveData,
  })
  const report = useQuery({ queryKey: ['executive', user.id, dataset.id, start, end, department],
    enabled: validDates,
    queryFn: async ({ signal }) => await getJson(params, signal) as ExecutiveData })
  return <>
    <PageHeader title="Executive Dashboard" actions={<div className="flex flex-wrap items-center gap-2">
      <label className="text-caption">From <Input type="date" aria-label="Start date" value={start} max={end} onChange={event => setStart(event.target.value)} /></label>
      <label className="text-caption">To <Input type="date" aria-label="End date" value={end} min={start} max={new Date().toISOString().slice(0, 10)} onChange={event => setEnd(event.target.value)} /></label>
      {user.role === 'admin' && <Select aria-label="Department" value={department} onChange={event => setDepartment(event.target.value)}>
        <option value="">All departments</option>{(allDepartments.data?.departments ?? []).map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
      </Select>}
    </div>}>{picker}</PageHeader>
    {!validDates && <ErrorState message="Choose valid dates with the end on or after the start and no later than today." />}
    {validDates && report.isPending && <LoadingState label="Loading executive dashboard" />}
    {validDates && report.isError && <ErrorState message={report.error.message} retry={() => void report.refetch()} />}
    {validDates && report.data && <>
      <section aria-label="Executive KPI summary" className="grid grid-cols-2 gap-gutter lg:grid-cols-3 xl:grid-cols-5">
        {labels.map(([key, title, path]) => canOpen(path) ? <Link to={path} key={key} className="panel min-w-0 p-panel hover:border-primary focus-visible:outline">
          <span className="text-caption text-muted-foreground">{title}</span>
          <strong className="mt-2 block break-words text-xl tabular-nums">{display(report.data!.metrics[key])}</strong>
        </Link> : <div key={key} className="panel min-w-0 p-panel"><span className="text-caption text-muted-foreground">{title}</span><strong className="mt-2 block break-words text-xl tabular-nums">{display(report.data!.metrics[key])}</strong></div>)}
      </section>
      <div className="grid gap-gutter xl:grid-cols-2">
        <Trend title="Transaction volume trends" rows={report.data.transaction_trend} field="count" path="/transactions" />
        <Distribution title="Risk severity distribution" values={report.data.severity_distribution} path="/risks" />
        <Trend title="Financial exposure trends" rows={report.data.exposure_trend} field="value" path="/controls" />
        <Panel title="Department risk comparison" path="/risks">
          {report.data.department_comparison.length ? <>
            <p className="sr-only">{report.data.department_comparison.map(row => `${row.department}: ${row.count} risks, ${row.critical} critical`).join('; ')}</p>
            <div aria-hidden className="h-48"><ResponsiveContainer width="100%" height="100%"><BarChart data={report.data.department_comparison} layout="vertical" accessibilityLayer={false}>
              <CartesianGrid horizontal={false} stroke="var(--gridline)" /><XAxis type="number" allowDecimals={false} />
              <YAxis dataKey="department" type="category" width={100} /><Tooltip />
              <Bar dataKey="count" fill="var(--chart-blue)" /><Bar dataKey="critical" fill="var(--chart-red)" />
            </BarChart></ResponsiveContainer></div>
          </> : <EmptyState title="No assessed departments" />}
        </Panel>
        <Panel title="Control effectiveness" path="/controls">{report.data.control_effectiveness ? <>
          <p className="sr-only">{report.data.control_effectiveness.passed} passed; {report.data.control_effectiveness.failed} exceptions</p>
          <div aria-hidden className="h-48"><ResponsiveContainer width="100%" height="100%"><BarChart
            data={[{ name: 'Passed', count: report.data.control_effectiveness.passed }, { name: 'Exceptions', count: report.data.control_effectiveness.failed }]}
            accessibilityLayer={false}><CartesianGrid stroke="var(--gridline)" horizontal={false} />
            <XAxis dataKey="name" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="count" fill="var(--chart-blue)" />
          </BarChart></ResponsiveContainer></div>
        </> : <EmptyState title="Unavailable until a control run completes" />}</Panel>
        <Distribution title="Risk category distribution" values={report.data.risk_categories} path="/risks" />
        <Heatmap data={matrix(report.data.heatmap)} />
        <Panel title="Recent audit findings" path="/audits">{report.data.recent_findings.length ? report.data.recent_findings.map(row =>
          <p key={row.id} className="border-b py-2 text-body">{row.title} · {row.severity} · {row.status}</p>) : <EmptyState title="No visible findings" />}</Panel>
        <Panel title="Overdue remediation" path="/remediation">{report.data.overdue_remediation.length ? report.data.overdue_remediation.map(row =>
          <p key={row.id} className="flex justify-between border-b py-2 text-body"><span>{row.description}</span><time>{row.due_date}</time></p>) : <EmptyState title="No overdue actions" />}</Panel>
        <Panel title="Model performance" path="/ai-governance"><p className="text-body">Precision {display(report.data.model_performance.precision)} · Recall {display(report.data.model_performance.recall)}</p></Panel>
      </div>
    </>}
  </>
}
export default function ExecutiveDashboard() {
  return <DatasetScope title="Executive Dashboard">{(dataset, picker) => <Content key={dataset.id} dataset={dataset} picker={picker} />}</DatasetScope>
}
