import { useQuery } from '@tanstack/react-query'
import { Drawer } from '@/components/ui/overlay'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { getJson } from '@/lib/api'
import type { CatalogPage, RecordRow } from '@/lib/catalog-data'
import { isObject, type ApiPath } from '@/lib/data'
import { RiskForm } from '@/features/risk-form'
import { Button } from '@/components/ui/button'
import { useState } from 'react'
import { useWorkspace } from '@/lib/workspace'
import { DocumentAccess, DocumentIndex } from '@/features/document-actions'
import { ModelActions } from '@/features/model-actions'
import { RiskAssessment } from '@/features/risk-assessment'
import { RiskAction } from '@/features/risk-action'
import { MetricChart } from '@/components/metric-chart'
import { ObjectView } from '@/components/object-view'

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

function DetailSection({ title, path }: { title: string; path: ApiPath }) {
  const query = useQuery({ queryKey: ['record-detail', path], queryFn: ({ signal }) => getJson(path, signal) })
  return <section className="space-y-3 border-t pt-4"><h3 className="font-semibold">{title}</h3>
    {query.isPending ? <LoadingState /> : query.isError ? <ErrorState message={query.error.message} retry={() => void query.refetch()} /> :
      <div className="text-body">{(title === 'Evaluations' || title === 'Drift') && isObject(query.data) && Array.isArray(query.data.items) ?
        query.data.items.length ? query.data.items.map((item, index) => <div key={index} className="mb-4">
          <MetricChart metrics={isObject(item) ? item.metrics : undefined} title={title} /></div>) :
          <p className="text-muted-foreground">No {title.toLowerCase()} recorded.</p> : <ObjectView value={query.data} />}</div>}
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
      {page === '/documents' && <DocumentAccess id={id} />}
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
