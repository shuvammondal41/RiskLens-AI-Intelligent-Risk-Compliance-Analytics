import { useQuery } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, RefreshCw, Search } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { RecordsTable } from '@/components/records-table'
import { DatasetScope, PageHeader } from '@/components/shell/page'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/fields'
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states'
import { getJson } from '@/lib/api'
import { catalog, decodeRecords, listPath, pageSize, type CatalogPage } from '@/lib/catalog-data'
import { destinations } from '@/lib/navigation'
import { useWorkspace } from '@/lib/workspace'
import { RecordDetail } from '@/features/record-detail'
import { AnomalyDetail } from '@/features/anomaly-detail'
import { AnomalyActions } from '@/features/anomaly-actions'
import { RiskForm } from '@/features/risk-form'
import { DocumentUpload } from '@/features/document-actions'
import { RemediationDetail } from '@/features/remediation-detail'
import { AuditCreate } from '@/features/audit-actions'
import { AuditDetail } from '@/features/audit-detail'
import { UserForm } from '@/features/user-form'
import type { RecordRow } from '@/lib/catalog-data'

function Records({ page, title, dataset, picker }: { page: CatalogPage; title: string; dataset?: string; picker?: ReactNode }) {
  const { user } = useWorkspace()
  const def = catalog[page]
  const [offset, setOffset] = useState(0)
  const [filter, setFilter] = useState('')
  const [selected, setSelected] = useState<RecordRow>()
  const [creatingRisk, setCreatingRisk] = useState(false)
  const [creatingAudit, setCreatingAudit] = useState(false)
  const [creatingUser, setCreatingUser] = useState(false)
  const [today, setToday] = useState(() => new Date().toISOString().slice(0, 10))
  const path = listPath(def, dataset, offset, today)
  const query = useQuery({
    queryKey: ['records', user.id, path],
    queryFn: async ({ signal }) => decodeRecords(def, await getJson(path, signal)),
  })
  const records = query.data ?? []
  const hasMore = !def.local && records.length > pageSize
  const current = def.local ? records : records.slice(0, pageSize)
  const needle = filter.trim().toLowerCase()
  const matches = needle ? current.filter(row => [...def.columns, ...(def.details ?? [])].some(([key]) =>
    String(row[key] ?? '').replaceAll('_', ' ').toLowerCase().includes(needle))) : current
  function move(nextOffset: number) {
    setOffset(nextOffset)
    setFilter('')
  }
  return <>
    <PageHeader title={title} actions={<>{page === '/risks' && dataset && user.permissions.includes('POST /api/v1/risks') &&
      <Button onClick={() => setCreatingRisk(true)}>Create risk</Button>}
      {page === '/audits' && dataset && user.permissions.includes('POST /api/v1/audits/engagements') &&
        <Button onClick={() => setCreatingAudit(true)}>Create engagement</Button>}
      {page === '/users' && user.permissions.includes('POST /api/v1/users') &&
        <Button onClick={() => setCreatingUser(true)}>Create user</Button>}
      <Button variant="outline" disabled={query.isFetching} onClick={() => {
      setToday(new Date().toISOString().slice(0, 10))
      void query.refetch()
    }}><RefreshCw />Refresh</Button></>}>
      {picker ? <div className="-ml-2.5">{picker}</div> : def.description}
    </PageHeader>
    {page === '/anomalies' && dataset && <AnomalyActions dataset={dataset} />}
    {page === '/documents' && <DocumentUpload />}
    {query.isPending ? <LoadingState /> : query.isError ?
      <ErrorState message={query.error.message} retry={() => void query.refetch()} /> :
      <section className="panel overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 p-panel">
          <div><h2>{page === '/data-quality' ? 'Validation rules' : page === '/anomalies' ? 'Scoring runs' : 'Records'}</h2>
            {picker && <p className="mt-1 text-body text-muted-foreground">{def.description}</p>}
          </div>
          <div className="relative w-full sm:max-w-64">
            <Search aria-hidden className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input type="search" value={filter} onChange={event => setFilter(event.target.value)}
              aria-label="Filter this page" placeholder="Filter this page…" className="pl-9" />
          </div>
        </div>
        {matches.length ? <RecordsTable caption={title} data={matches} def={def}
          onInspect={['/anomalies', '/risks', '/audits', '/remediation', '/ai-governance', '/documents', '/users'].includes(page) ? setSelected : undefined} /> :
          <EmptyState title={needle ? 'No matching records on this page' : 'No records available'}
            action={needle ? <Button variant="outline" onClick={() => setFilter('')}>Clear filter</Button> : undefined}>
            {needle ? 'Try another term or clear the filter.' : 'No records were returned for your current scope.'}
          </EmptyState>}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t px-panel py-3 text-caption text-muted-foreground">
          <p aria-live="polite">{matches.length} of {current.length} on this page · Sort and filter apply to this page</p>
          {(!def.local && (offset > 0 || hasMore)) && <div className="flex items-center gap-2">
            <Button variant="outline" size="icon" disabled={!offset} aria-label="Previous page" onClick={() => move(offset - pageSize)}><ChevronLeft /></Button>
            Page {offset / pageSize + 1}
            <Button variant="outline" size="icon" disabled={!hasMore} aria-label="Next page" onClick={() => move(offset + pageSize)}><ChevronRight /></Button>
          </div>}
        </div>
      </section>}
    {selected && (page === '/users' ? <UserForm row={selected} close={() => setSelected(undefined)} /> :
      page === '/audits' ? <AuditDetail id={String(selected.id)} close={() => setSelected(undefined)} /> :
      page === '/remediation' ? <RemediationDetail row={selected} close={() => setSelected(undefined)} /> : page === '/anomalies' ?
      <AnomalyDetail id={String(selected.id)} model={String(selected.model_version_id)} close={() => setSelected(undefined)} /> :
      <RecordDetail page={page} row={selected} dataset={dataset} close={() => setSelected(undefined)} />)}
    {creatingRisk && dataset && <RiskForm dataset={dataset} close={() => setCreatingRisk(false)} />}
    {creatingAudit && dataset && <AuditCreate dataset={dataset} close={() => setCreatingAudit(false)} />}
    {creatingUser && <UserForm close={() => setCreatingUser(false)} />}
  </>
}

export default function Catalog({ page }: { page: CatalogPage }) {
  const title = destinations.find(item => item.path === page)!.title
  return catalog[page].dataset
    ? <DatasetScope title={title}>{(dataset, picker) =>
      <Records key={dataset.id} page={page} title={title} dataset={dataset.id} picker={picker} />}</DatasetScope>
    : <Records page={page} title={title} />
}
