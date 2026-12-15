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
import { label } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

const execution = z.object({ start: z.iso.date(), end: z.iso.date(), controls: z.array(z.string()).min(1).max(20) })
type Run = { id: string; status: string; definition_id: string; started_at: string | null; completed_at: string | null }

function RunDetail({ id, close }: { id: string; close: () => void }) {
  const detail = useQuery({ queryKey: ['control-run', id], queryFn: ({ signal }) => getJson(`/api/v1/control-runs/${id}`, signal) })
  const results = useQuery({ queryKey: ['control-results', id], queryFn: ({ signal }) => getJson(`/api/v1/control-runs/${id}/results`, signal) })
  return <Drawer open title="Control execution" description="Pass/fail and exception evidence" onOpenChange={open => { if (!open) close() }} className="max-w-xl">
    {detail.isPending || results.isPending ? <LoadingState /> : detail.isError ? <ErrorState message={detail.error.message} /> :
      results.isError ? <ErrorState message={results.error.message} /> : <div className="space-y-5 text-body">
        <section><h3 className="font-semibold">Execution summary</h3><pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(detail.data, null, 2)}</pre></section>
        <section><h3 className="font-semibold">Results and exceptions</h3><pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(results.data, null, 2)}</pre></section>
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
  }, onSuccess: () => { setError(''); void cache.invalidateQueries({ queryKey: ['control-history', dataset] }) }, onError: e => setError(e.message) })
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
    <section className="panel overflow-hidden"><div className="flex justify-between p-panel"><h2>Control catalogue</h2><span className="text-body text-muted-foreground">Risk and Control Matrix</span></div>
      {definitions.isPending ? <LoadingState /> : definitions.isError ? <ErrorState message={definitions.error.message} retry={() => void definitions.refetch()} /> :
        <RecordsTable data={definitions.data} def={catalog['/controls']} caption="Control catalogue" />}</section>
    <section className="panel p-panel"><h2>Execution history</h2>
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
