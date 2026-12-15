import { useQuery } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, RefreshCw, Search } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { RecordsTable } from '@/components/records-table'
import { DatasetScope, PageHeader } from '@/components/shell/page'
import { Button } from '@/components/ui/button'
import { Input, Select } from '@/components/ui/fields'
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
  const [draft, setDraft] = useState('')
  const [status, setStatus] = useState('')
  const [selected, setSelected] = useState<RecordRow>()
  const [creatingRisk, setCreatingRisk] = useState(false)
  const [creatingAudit, setCreatingAudit] = useState(false)
  const [creatingUser, setCreatingUser] = useState(false)
  const [today, setToday] = useState(() => new Date().toISOString().slice(0, 10))
  const path = listPath(def, dataset, offset, today, pageSize + 1, page === '/risks' ? filter : undefined,
    page === '/risks' ? status : undefined)
  const query = useQuery({
    queryKey: ['records', user.id, path],
    queryFn: async ({ signal }) => decodeRecords(def, await getJson(path, signal)),
  })
  const records = query.data ?? []
  const hasMore = !def.local && records.length > pageSize
  const current = def.local ? records : records.slice(0, pageSize)
  const needle = filter.trim().toLowerCase()
  const matches = page === '/risks' ? current : needle ? current.filter(row => [...def.columns, ...(def.details ?? [])].some(([key]) =>
    String(row[key] ?? '').replaceAll('_', ' ').toLowerCase().includes(needle))) : current
  function move(nextOffset: number) {
    setOffset(nextOffset)
    if (page !== '/risks') setFilter('')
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
          <form className="flex w-full flex-wrap items-center gap-2 sm:w-auto" onSubmit={event => {
            event.preventDefault(); if (page === '/risks') { setFilter(draft.trim()); setOffset(0) }
          }}>
          <div className="relative w-full sm:max-w-64">
            <Search aria-hidden className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input type="search" value={page === '/risks' ? draft : filter} maxLength={200}
              onChange={event => page === '/risks' ? setDraft(event.target.value) : setFilter(event.target.value)}
              aria-label={page === '/risks' ? 'Search risks' : 'Filter this page'}
              placeholder={page === '/risks' ? 'Search risks…' : 'Filter this page…'} className="pl-9" />
          </div>
          {page === '/risks' && <><Select aria-label="Risk status" value={status} onChange={event => { setStatus(event.target.value); setOffset(0) }}>
            <option value="">All statuses</option><option value="open">Open</option><option value="mitigating">Mitigating</option>
            <option value="accepted">Accepted</option><option value="closed">Closed</option></Select>
            <Button type="submit">Search</Button>
            {(filter || status) && <Button variant="outline" onClick={() => { setDraft(''); setFilter(''); setStatus(''); setOffset(0) }}>Clear</Button>}</>}
          </form>
        </div>
        {matches.length ? <RecordsTable caption={title} data={matches} def={def}
          onInspect={['/anomalies', '/risks', '/audits', '/remediation', '/ai-governance', '/documents', '/users'].includes(page) ? setSelected : undefined} /> :
          <EmptyState title={page === '/risks' && (needle || status) ? 'No matching risks' : needle ? 'No matching records on this page' : 'No records available'}
            action={needle ? <Button variant="outline" onClick={() => { setFilter(''); setDraft(''); setStatus(''); setOffset(0) }}>
              {page === '/risks' ? 'Clear search and filters' : 'Clear filter'}</Button> : undefined}>
            {needle ? 'Try another term or clear the filter.' : 'No records were returned for your current scope.'}
          </EmptyState>}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t px-panel py-3 text-caption text-muted-foreground">
          <p aria-live="polite">{matches.length} of {current.length} on this page · {page === '/risks' ? 'Search and status apply across all pages' : 'Sort and filter apply to this page'}</p>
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
