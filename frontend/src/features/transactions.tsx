import { useQuery } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { RecordsTable } from '@/components/records-table'
import { DatasetScope, PageHeader } from '@/components/shell/page'
import { Button } from '@/components/ui/button'
import { Input, Select } from '@/components/ui/fields'
import { Drawer } from '@/components/ui/overlay'
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states'
import { getJson } from '@/lib/api'
import { catalog, decodeRecords, pageSize, type RecordRow } from '@/lib/catalog-data'
import { count, isObject, queryPath } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

function Detail({ row, dataset, close }: { row: RecordRow; dataset: string; close: () => void }) {
  const path = queryPath(`/api/v1/transactions/${row.id}`, { dataset_id: dataset })
  const query = useQuery({ queryKey: ['transaction-detail', path], queryFn: ({ signal }) => getJson(path, signal) })
  const data = isObject(query.data) ? query.data : undefined
  function section(title: string, key: string) {
    const items = data?.[key]
    return <section className="space-y-2 border-t pt-4"><h3 className="font-semibold">{title}</h3>
      {Array.isArray(items) && items.length ? items.map((item, index) =>
        <pre key={index} className="overflow-auto rounded-md bg-muted p-3 text-xs whitespace-pre-wrap">{JSON.stringify(item, null, 2)}</pre>) :
        <p className="text-body text-muted-foreground">No {title.toLowerCase()} recorded for this invoice.</p>}
    </section>
  }
  return <Drawer title={`Invoice ${row.invoice_number}`} description="Source records and evidence" open onOpenChange={open => { if (!open) close() }}>
    {query.isPending ? <LoadingState /> : query.isError ? <ErrorState message={query.error.message} retry={() => void query.refetch()} /> : data ?
      <div className="space-y-4 text-body">
        <p><strong>Vendor:</strong> {String(data.vendor)}</p>
        <p><strong>Amount:</strong> {String(data.currency)} {String(data.gross_amount)}</p>
        <p><strong>Status:</strong> {String(data.status)}</p>
        <section className="border-t pt-4"><h3 className="font-semibold">Purchase order</h3>
          <p>{isObject(data.purchase_order) ? String(data.purchase_order.source_record_id) : 'No purchase order linked.'}</p></section>
        {section('Approvals', 'approvals')}{section('Payments', 'payments')}{section('Risk flags and evidence', 'risk_flags')}
      </div> : <ErrorState message="The transaction detail response is invalid." />}
  </Drawer>
}

function TransactionRecords({ dataset, picker }: { dataset: string; picker: ReactNode }) {
  const { user } = useWorkspace()
  const [draft, setDraft] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<RecordRow>()
  const path = queryPath('/api/v1/transactions', { dataset_id: dataset, limit: pageSize, envelope: 'true', offset,
    ...(search ? { search } : {}), ...(status ? { status } : {}) })
  const query = useQuery({ queryKey: ['transactions', user.id, path], queryFn: async ({ signal }) => {
    const data = await getJson(path, signal)
    if (isObject(data) && count(data.total) && data.offset === offset && data.limit === pageSize) {
      return { rows: decodeRecords(catalog['/transactions'], data.items), total: data.total }
    }
    // Existing list-only API versions still support bounded paging.
    return { rows: decodeRecords(catalog['/transactions'], data), total: null }
  } })
  const rows = query.data?.rows ?? []
  const total = query.data?.total
  const last = total == null ? rows.length < pageSize : offset + rows.length >= total
  return <>
    <PageHeader title="Transactions">{picker}</PageHeader>
    <section className="panel overflow-hidden">
      <form className="flex flex-wrap items-end gap-3 p-panel" onSubmit={event => { event.preventDefault(); setSearch(draft.trim()); setOffset(0) }}>
        <label className="min-w-52 flex-1 text-body">Invoice or vendor
          <Input type="search" value={draft} maxLength={120} onChange={event => setDraft(event.target.value)} placeholder="Search all transactions" /></label>
        <label className="text-body">Status
          <Select value={status} onChange={event => { setStatus(event.target.value); setOffset(0) }}>
            <option value="">All statuses</option><option value="draft">Draft</option><option value="posted">Posted</option><option value="void">Void</option>
          </Select></label>
        <Button type="submit">Search</Button>
        {(search || status) && <Button type="button" variant="outline" onClick={() => { setDraft(''); setSearch(''); setStatus(''); setOffset(0) }}>Clear</Button>}
      </form>
      {query.isPending ? <LoadingState /> : query.isError ? <ErrorState message={query.error.message} retry={() => void query.refetch()} /> :
        rows.length ? <RecordsTable def={catalog['/transactions']} data={rows} caption="Transactions" sortable={false} onInspect={setSelected} /> :
          <EmptyState title="No transactions found">Try another search or dataset.</EmptyState>}
      <div className="flex items-center justify-between border-t p-3 text-body">
        <span>Page {offset / pageSize + 1} · {rows.length}{total != null ? ` of ${total}` : ''} transactions</span>
        <div className="flex gap-2"><Button variant="outline" disabled={!offset || query.isFetching} onClick={() => setOffset(Math.max(0, offset - pageSize))}>Previous</Button>
          <Button variant="outline" disabled={!query.data || last || query.isFetching} onClick={() => setOffset(offset + pageSize)}>Next</Button></div>
      </div>
    </section>
    {selected && <Detail row={selected} dataset={dataset} close={() => setSelected(undefined)} />}
  </>
}

export default function Transactions() {
  return <DatasetScope title="Transactions">{(dataset, picker) =>
    <TransactionRecords key={dataset.id} dataset={dataset.id} picker={picker} />}</DatasetScope>
}
