import { useQuery } from '@tanstack/react-query'
import { Drawer } from '@/components/ui/overlay'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { getJson } from '@/lib/api'
import type { CatalogPage, RecordRow } from '@/lib/catalog-data'
import { isObject, label, type ApiPath } from '@/lib/data'
import { RiskForm } from '@/features/risk-form'
import { Button } from '@/components/ui/button'
import { useState } from 'react'
import { useWorkspace } from '@/lib/workspace'
import { DocumentIndex } from '@/features/document-actions'
import { ModelActions } from '@/features/model-actions'
import { RiskAssessment } from '@/features/risk-assessment'
import { RiskAction } from '@/features/risk-action'

type Section = [string, ApiPath]
function paths(page: CatalogPage, id: string): Section[] {
  switch (page) {
    case '/anomalies': return [['Scores and review status', `/api/v1/anomalies/runs/${id}`], ['Feature explanations', `/api/v1/anomalies/runs/${id}/explanations`]]
    case '/risks': return [['Risk profile', `/api/v1/risks/${id}`], ['Assessments', `/api/v1/risks/${id}/assessments`], ['Controls', `/api/v1/risks/${id}/controls`], ['Evidence', `/api/v1/risks/${id}/evidence`], ['History', `/api/v1/risks/${id}/history`]]
    case '/audits': return [['Engagement', `/api/v1/audits/engagements/${id}`], ['Findings', `/api/v1/audits/engagements/${id}/findings`], ['History', `/api/v1/audits/engagements/${id}/history`]]
    case '/ai-governance': return [['Model card', `/api/v1/model-governance/versions/${id}/card`], ['Evaluations', `/api/v1/model-governance/versions/${id}/evaluations`], ['Drift', `/api/v1/model-governance/versions/${id}/drift`], ['Approvals', `/api/v1/model-governance/versions/${id}/approvals`]]
    case '/documents': return [['Authorized source', `/api/v1/copilot/documents/${id}/source`]]
    default: return []
  }
}

function Value({ value }: { value: unknown }) {
  if (value == null || value === '') return <span className="text-muted-foreground">Unavailable</span>
  if (Array.isArray(value)) return value.length ? <ul className="space-y-2">{value.map((item, i) =>
    <li key={i} className="rounded-md border p-2"><Value value={item} /></li>)}</ul> : <span className="text-muted-foreground">No records</span>
  if (isObject(value)) return <dl className="space-y-2">{Object.entries(value).map(([key, item]) =>
    <div key={key} className="grid gap-1 border-b pb-2"><dt className="text-caption text-muted-foreground">{label(key)}</dt>
      <dd className="wrap-anywhere"><Value value={item} /></dd></div>)}</dl>
  return <span>{typeof value === 'boolean' ? value ? 'Yes' : 'No' : String(value)}</span>
}

function DetailSection({ title, path }: { title: string; path: ApiPath }) {
  const query = useQuery({ queryKey: ['record-detail', path], queryFn: ({ signal }) => getJson(path, signal) })
  return <section className="space-y-3 border-t pt-4"><h3 className="font-semibold">{title}</h3>
    {query.isPending ? <LoadingState /> : query.isError ? <ErrorState message={query.error.message} retry={() => void query.refetch()} /> :
      <div className="text-body"><Value value={query.data} /></div>}
  </section>
}

export function RecordDetail({ page, row, dataset, close }: { page: CatalogPage; row: RecordRow; dataset?: string; close: () => void }) {
  const { user } = useWorkspace()
  const [editing, setEditing] = useState(false)
  const id = String(row[page === '/ai-governance' ? 'version_id' : 'id'])
  const risk = useQuery({ queryKey: ['risk-edit', id], enabled: page === '/risks',
    queryFn: ({ signal }) => getJson(`/api/v1/risks/${id}`, signal) })
  const sections = paths(page, id)
  return <Drawer open onOpenChange={open => { if (!open) close() }} title={String(row.title ?? row.name ?? row.invoice_number ?? row.code ?? id)} description="Scoped record details" className="max-w-xl">
    <div className="space-y-4">{page === '/risks' && dataset && user.permissions.includes('PUT /api/v1/risks/{risk_id}') &&
      <Button onClick={() => setEditing(true)}>Edit risk</Button>}
      {page === '/documents' && <DocumentIndex id={id} status={String(row.status)} />}
      {page === '/ai-governance' && <ModelActions id={id} />}
      {page === '/risks' && user.permissions.includes('POST /api/v1/risks/{risk_id}/assessments') &&
        (risk.isPending ? <LoadingState /> : risk.isError ? <ErrorState message={risk.error.message} /> :
          <RiskAssessment id={id} risk={risk.data} />)}
      {page === '/risks' && user.permissions.includes('POST /api/v1/risks/{risk_id}/actions') && !risk.isPending && !risk.isError &&
        <RiskAction id={id} risk={risk.data} />}
      {sections.length ? sections.map(([title, path]) =>
      <DetailSection key={path} title={title} path={path} />) :
      <p className="text-body text-muted-foreground">Additional details are unavailable from this API.</p>}
      {editing && dataset && (risk.isPending ? <LoadingState /> : risk.isError ? <ErrorState message={risk.error.message} /> :
        isObject(risk.data) ? <RiskForm dataset={dataset} row={risk.data} close={() => setEditing(false)} /> :
          <ErrorState message="Invalid risk detail response." />)}</div>
  </Drawer>
}
