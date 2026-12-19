import { z } from 'zod'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/fields'
import { apiFetch } from '@/lib/auth'
import { getJson } from '@/lib/api'
import { queryPath } from '@/lib/data'
import { notify } from '@/lib/toast'
import { useWorkspace } from '@/lib/workspace'

const datasets = [
  ['transactions', 'Financial transactions'],
  ['control_results', 'Control testing results'],
  ['control_violations', 'Control violations'],
  ['risks', 'Risk register'],
  ['audit_findings', 'Audit findings'],
  ['remediation_actions', 'Remediation actions'],
  ['model_evaluations', 'Model evaluation results'],
  ['data_quality', 'Data quality reports'],
] as const

interface Engagement { id: string; title: string }

export function ReportDownloads({ datasetId }: { datasetId: string }) {
  const { user } = useWorkspace()
  const [kind, setKind] = useState<string>(datasets[0][0])
  const [format, setFormat] = useState<'csv' | 'xlsx'>('csv')
  const [offset, setOffset] = useState(0)
  const [engagement, setEngagement] = useState('')
  const [busy, setBusy] = useState(false)
  const allowed = user.permissions.includes('GET /api/v1/reports/exports/{kind}.{format}')
  const engagements = useQuery({
    queryKey: ['report-engagements', user.id, datasetId],
    enabled: allowed,
    queryFn: async () => {
      const result = await getJson(queryPath('/api/v1/audits/engagements', { dataset_id: datasetId, limit: 100 }))
      if (!Array.isArray(result)) throw new Error('Engagement list unavailable')
      return result.filter((value): value is Engagement => typeof value === 'object' && value !== null && typeof value.id === 'string' && typeof value.title === 'string')
    },
  })
  async function snapshot(audit: boolean) {
    setBusy(true)
    try {
      const body = audit ? { kind: 'audit', dataset_id: datasetId, engagement_id: engagement }
        : { kind, dataset_id: datasetId, offset }
      const created = await apiFetch('/api/v1/reports', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
        body: JSON.stringify(body), signal: AbortSignal.timeout(20_000),
      })
      if (!created.ok) throw new Error(`Snapshot request failed (HTTP ${created.status}).`)
      const { job_id } = z.object({ job_id: z.string().uuid() }).parse(await created.json())
      for (let attempt = 0; attempt < 30; attempt++) {
        const state = z.object({ status: z.enum(['queued', 'ready', 'failed']) })
          .parse(await getJson(`/api/v1/reports/${job_id}`))
        if (state.status === 'failed') throw new Error('Snapshot failed. Check permissions and report size.')
        if (state.status === 'ready') {
          await save(`/api/v1/reports/${job_id}/download`, `risklens-${job_id}.${audit ? 'md' : 'csv'}`)
          return
        }
        await new Promise(resolve => window.setTimeout(resolve, 500))
      }
      throw new Error(`Snapshot ${job_id} is still queued. Contact your administrator.`)
    } catch (error) {
      notify(error instanceof Error ? error.message : 'Snapshot failed', 'error')
    } finally { setBusy(false) }
  }
  async function save(path: `/api/v1/${string}`, name: string) {
    setBusy(true)
    try {
      const response = await apiFetch(path, { signal: AbortSignal.timeout(60_000) })
      if (!response.ok) throw new Error(`Download failed (HTTP ${response.status}).`)
      const blob = await response.blob()
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = name
      anchor.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
      const next = response.headers.get('X-Next-Offset')
      if (next) setOffset(Number(next))
      notify('Download requested. Check your browser’s downloads.')
    } catch (error) {
      notify(error instanceof Error ? error.message : 'Download failed', 'error')
    } finally { setBusy(false) }
  }
  return <section className="panel max-w-5xl space-y-4 p-panel">
    <h2>Client reporting downloads</h2>
    {!allowed ? <p>Detailed exports are unavailable for your role.</p> : <>
      <div className="flex flex-wrap items-end gap-3">
        <label>Dataset<Select aria-label="Export dataset" value={kind} onChange={event => { setKind(event.target.value); setOffset(0) }}>
          {datasets.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select></label>
        <label>Format<Select aria-label="Export format" value={format} onChange={event => setFormat(event.target.value as 'csv' | 'xlsx')}>
          <option value="csv">CSV</option><option value="xlsx">Excel</option>
        </Select></label>
        <label>Row offset<input className="field" type="number" min="0" max="10000000" step="10000" aria-label="Row offset" value={offset} onChange={event => setOffset(Math.max(0, Number(event.target.value) || 0))} /></label>
        <Button disabled={busy} onClick={() => void save(queryPath(`/api/v1/reports/exports/${kind}.${format}`, { dataset_id: datasetId, offset }), `risklens-${kind}-${offset}.${format}`)}>Download dataset</Button>
        {format === 'csv' && <Button variant="outline" disabled={busy} onClick={() => void snapshot(false)}>Download CSV snapshot</Button>}
      </div>
      <p className="text-sm text-muted-foreground">Exports contain up to 10,000 rows per file. Download the next offset to continue.</p>
      <div className="flex flex-wrap items-end gap-3">
        <label>Audit engagement<Select aria-label="Audit engagement" value={engagement} onChange={event => setEngagement(event.target.value)}>
          <option value="">Select an engagement</option>
          {engagements.data?.map(row => <option key={row.id} value={row.id}>{row.title}</option>)}
        </Select></label>
        <Button disabled={busy || !engagement} onClick={() => void save(`/api/v1/reports/audits/${engagement}.pdf`, `risklens-audit-${engagement}.pdf`)}>Download audit PDF</Button>
        <Button variant="outline" disabled={busy || !engagement} onClick={() => void snapshot(true)}>Download Markdown snapshot</Button>
      </div>
      {engagements.isError && <p role="alert">Engagements could not be loaded.</p>}
    </>}
  </section>
}
