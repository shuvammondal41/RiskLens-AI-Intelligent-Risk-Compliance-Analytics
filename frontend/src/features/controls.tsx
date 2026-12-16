import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { z } from 'zod'
import { RecordsTable } from '@/components/records-table'
import { DatasetScope, PageHeader } from '@/components/shell/page'
import { Button } from '@/components/ui/button'
import { Input, Select } from '@/components/ui/fields'
import { Drawer } from '@/components/ui/overlay'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { getJson, sendJson } from '@/lib/api'
import { catalog, decodeRecords } from '@/lib/catalog-data'
import { isObject, label } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

const execution = z.object({ start: z.iso.date(), end: z.iso.date(), controls: z.array(z.string()).min(1).max(20) })
type Run = { id: string; status: string; definition_id: string; started_at: string | null; completed_at: string | null }

function RunDetail({ id, close }: { id: string; close: () => void }) {
  const [exceptionId, setExceptionId] = useState('')
  const [offset, setOffset] = useState(0)
  const detail = useQuery({ queryKey: ['control-run', id], queryFn: ({ signal }) => getJson(`/api/v1/control-runs/${id}`, signal) })
  const results = useQuery({ queryKey: ['control-results', id, offset], queryFn: ({ signal }) =>
    getJson(`/api/v1/control-runs/${id}/results?limit=51&offset=${offset}`, signal) })
  const evidence = useQuery({ queryKey: ['control-evidence', exceptionId], enabled: !!exceptionId,
    queryFn: ({ signal }) => getJson(`/api/v1/control-exceptions/${exceptionId}/evidence`, signal) })
  const summary = isObject(detail.data) && isObject(detail.data.summary) ? detail.data.summary : undefined
  const exceptions = Array.isArray(results.data) ? results.data.slice(0, 50) : []
  return <Drawer open title="Control execution" description="Pass/fail and exception evidence" onOpenChange={open => { if (!open) close() }} className="max-w-xl">
    {detail.isPending || results.isPending ? <LoadingState /> : detail.isError ? <ErrorState message={detail.error.message} /> :
      results.isError ? <ErrorState message={results.error.message} /> : <div className="space-y-5 text-body">
        <section><h3 className="font-semibold">Execution result</h3><p>Status: {isObject(detail.data) ? String(detail.data.status) : 'Unavailable'}</p>
          <dl className="mt-2 grid grid-cols-2 gap-3">{['records_processed', 'exception_count', 'not_evaluated_count', 'duration_seconds'].map(key =>
            <div key={key}><dt className="text-muted-foreground">{label(key)}</dt><dd className="font-semibold tabular-nums">{summary?.[key] == null ? 'Unavailable' : String(summary[key])}</dd></div>)}</dl>
          <p className="mt-2 text-muted-foreground">Exceptions are failed control checks. A record can have more than one exception; no pass rate is inferred.</p></section>
        <section><h3 className="font-semibold">Exceptions</h3>{exceptions.length ? <ul className="mt-2 divide-y">{exceptions.map((item, index) =>
          <li key={index} className="flex items-center justify-between gap-2 py-2">{isObject(item) ? `${String(item.description)} · ${String(item.severity)}` : 'Invalid exception'}
            {isObject(item) && typeof item.id === 'string' && <Button variant="outline" size="sm" onClick={() => setExceptionId(String(item.id))}>Evidence</Button>}</li>)}</ul> :
          <p className="text-muted-foreground">No exceptions returned for this run.</p>}
          <div className="mt-2 flex gap-2"><Button variant="outline" disabled={!offset} onClick={() => setOffset(offset - 50)}>Previous</Button>
            <Button variant="outline" disabled={!Array.isArray(results.data) || results.data.length <= 50} onClick={() => setOffset(offset + 50)}>Next</Button></div></section>
        {exceptionId && <section className="border-t pt-4"><h3 className="font-semibold">Exception evidence</h3>
          {evidence.isPending ? <LoadingState /> : evidence.isError ? <ErrorState message={evidence.error.message} /> :
            <pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(evidence.data, null, 2)}</pre>}</section>}
      </div>}
  </Drawer>
}

function ControlsContent({ dataset, picker }: { dataset: string; picker: ReactNode }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [control, setControl] = useState('')
  const [error, setError] = useState('')
  const [selected, setSelected] = useState<string>()
  const [offset, setOffset] = useState(0)
  const definitions = useQuery({ queryKey: ['control-definitions'], queryFn: async ({ signal }) =>
    decodeRecords(catalog['/controls'], await getJson('/api/v1/controls', signal)) })
  const history = useQuery({ queryKey: ['control-history', dataset, offset], queryFn: async ({ signal }) => {
    const data = await getJson(`/api/v1/control-runs?dataset_id=${encodeURIComponent(dataset)}&limit=26&offset=${offset}`, signal)
    if (!Array.isArray(data)) throw new Error('Invalid control history response.')
    return data as Run[]
  } })
  const run = useMutation({ mutationFn: async () => {
    const parsed = execution.safeParse({ start, end, controls: [control] })
    if (!parsed.success || start > end) throw new Error('Choose a control and a valid date range.')
    return sendJson('/api/v1/control-runs', 'POST', { dataset_id: dataset, ...parsed.data, as_of: new Date().toISOString() })
  }, onSuccess: () => { setOffset(0); setError(''); void cache.invalidateQueries({ queryKey: ['control-history', dataset] }) }, onError: e => setError(e.message) })
  const rows = history.data?.slice(0, 25) ?? []
  return <>
    <PageHeader title="Internal Controls">{picker}</PageHeader>
    <section className="panel p-panel"><h2>Execute a control</h2>
      {user.permissions.includes('POST /api/v1/control-runs') ? <form className="mt-4 flex flex-wrap items-end gap-3" onSubmit={event => { event.preventDefault(); run.mutate() }}>
        <label className="text-body">Control<Select required value={control} onChange={event => setControl(event.target.value)}><option value="">Select control</option>
          {definitions.data?.map(item => <option key={String(item.code)} value={String(item.code)}>{String(item.code)} · {String(item.name)}</option>)}</Select></label>
        <label className="text-body">Start<Input required type="date" value={start} onChange={event => setStart(event.target.value)} /></label>
        <label className="text-body">End<Input required type="date" value={end} onChange={event => setEnd(event.target.value)} /></label>
        <Button type="submit" disabled={run.isPending || definitions.isPending}>Run control</Button>
        {error && <p role="alert" className="w-full text-danger">{error}</p>}
        {run.isSuccess && <p role="status" className="w-full">Execution queued. Refresh history to track the result.</p>}
      </form> : <p className="mt-3 text-body text-muted-foreground">Execution is unavailable for your role.</p>}
    </section>
    <section className="panel overflow-hidden"><div className="flex justify-between p-panel"><h2>Control catalogue</h2></div>
      {definitions.isPending ? <LoadingState /> : definitions.isError ? <ErrorState message={definitions.error.message} retry={() => void definitions.refetch()} /> :
        <RecordsTable data={definitions.data} def={catalog['/controls']} caption="Control catalogue" />}</section>
    {definitions.data && <section className="panel overflow-auto p-panel"><h2>Risk and Control Matrix</h2>
      <table className="mt-3 w-full min-w-[600px] text-left text-body"><thead><tr><th>Control</th><th>Risk</th><th>Objective</th><th>Evidence</th><th>Corrective action</th></tr></thead>
        <tbody>{definitions.data.map(item => <tr key={String(item.code)} className="border-t align-top">
          {[item.code, item.risk, item.objective, item.evidence, item.action].map((value, i) =>
            <td key={i} className="px-2 py-3">{value == null ? 'Unavailable' : String(value)}</td>)}</tr>)}</tbody></table></section>}
    <section className="panel p-panel"><div className="flex flex-wrap items-center justify-between gap-2">
      <h2>Execution history</h2>
      <Button variant="outline" disabled={history.isFetching} onClick={() => void history.refetch()}>Refresh history</Button>
    </div>
      {history.isPending ? <LoadingState /> : history.isError ? <ErrorState message={history.error.message} retry={() => void history.refetch()} /> :
        <><ul className="mt-3 divide-y">{rows.map(item => <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-body">
          <span>{label(item.status)} · {item.definition_id}</span><Button variant="outline" onClick={() => setSelected(item.id)}>View results</Button></li>)}</ul>
          {!rows.length && <p className="text-body text-muted-foreground">No executions yet.</p>}
          <div className="flex gap-2"><Button variant="outline" disabled={!offset} onClick={() => setOffset(offset - 25)}>Previous</Button>
            <Button variant="outline" disabled={(history.data?.length ?? 0) <= 25} onClick={() => setOffset(offset + 25)}>Next</Button></div></>}
    </section>
    {selected && <RunDetail id={selected} close={() => setSelected(undefined)} />}
  </>
}

export default function Controls() { return <DatasetScope title="Internal Controls">{(dataset, picker) =>
  <ControlsContent key={dataset.id} dataset={dataset.id} picker={picker} />}</DatasetScope> }
