import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { z } from 'zod'
import { DatasetScope, PageHeader } from '@/components/shell/page'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/fields'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { apiFetch } from '@/lib/auth'
import { getJson, sendJson } from '@/lib/api'
import { isObject, label } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'
import { ObjectView } from '@/components/object-view'

const fileSchema = z.custom<File>(value => value instanceof File && value.size > 0 && value.size <= 5 * 1024 * 1024 &&
  /\.(csv|xlsx)$/i.test(value.name), 'Choose a CSV or XLSX file up to 5 MiB.')

function JsonPanel({ title, path }: { title: string; path: `/api/v1/${string}` }) {
  const query = useQuery({ queryKey: ['quality', path], queryFn: ({ signal }) => getJson(path, signal) })
  return <section className="panel p-panel"><h2>{title}</h2>
    {query.isPending ? <LoadingState /> : query.isError ? <ErrorState message={query.error.message} retry={() => void query.refetch()} /> :
      <div className="mt-3 max-h-80 overflow-auto text-body"><ObjectView value={query.data} /></div>}</section>
}

function QualityContent({ dataset, picker }: { dataset: string; picker: ReactNode }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [file, setFile] = useState<File>()
  const [uploadId, setUploadId] = useState('')
  const [runId, setRunId] = useState('')
  const [error, setError] = useState('')
  const [asOf, setAsOf] = useState(new Date().toISOString().slice(0, 10))
  const rules = useQuery({ queryKey: ['quality-rules'], queryFn: ({ signal }) => getJson('/api/v1/data-quality/rules', signal) })
  const upload = useMutation({ mutationFn: async () => {
    const checked = fileSchema.safeParse(file)
    if (!checked.success) throw new Error(checked.error.issues[0].message)
    const filename = checked.data.name
    const type = /\.csv$/i.test(filename) ? 'text/csv' : 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    const path = `/api/v1/data-quality/uploads?dataset_id=${encodeURIComponent(dataset)}&filename=${encodeURIComponent(filename)}` as const
    const response = await apiFetch(path, { method: 'POST', body: checked.data, headers: { 'Content-Type': type }, signal: AbortSignal.timeout(30_000) })
    if (!response.ok) throw new Error(`Upload failed: HTTP ${response.status}.`)
    const value: unknown = await response.json()
    if (!isObject(value) || typeof value.id !== 'string') throw new Error('Invalid upload response.')
    return value.id
  }, onSuccess: id => { setUploadId(id); setRunId(''); setError('') }, onError: e => setError(e.message) })
  const validate = useMutation({ mutationFn: async () => {
    const date = z.iso.date().safeParse(asOf)
    if (!date.success) throw new Error('Enter a valid reporting date.')
    const response = await sendJson(`/api/v1/data-quality/uploads/${uploadId}/validations`, 'POST', { as_of: date.data })
    if (!isObject(response) || typeof response.id !== 'string') throw new Error('Invalid validation response.')
    return response.id
  }, onSuccess: id => { setRunId(id); setError(''); void cache.invalidateQueries({ queryKey: ['quality'] }) }, onError: e => setError(e.message) })
  return <>
    <PageHeader title="Data Quality">{picker}</PageHeader>
    <section className="panel p-panel"><h2>Upload and validate</h2>
      <p className="mt-2 text-body text-muted-foreground">Earlier uploads cannot be browsed here after a reload because the backend does not expose an upload-list endpoint.</p>
      {user.permissions.includes('POST /api/v1/data-quality/uploads') ? <div className="mt-4 space-y-4 text-body">
        <label className="block">CSV or XLSX file<Input type="file" accept=".csv,.xlsx" onChange={event => setFile(event.target.files?.[0])} /></label>
        <Button disabled={!file || upload.isPending || validate.isPending} onClick={() => upload.mutate()}>Upload file</Button>
        {uploadId && <div className="flex flex-wrap items-end gap-3 border-t pt-4">
          <label>Validation date<Input type="date" value={asOf} onChange={event => setAsOf(event.target.value)} /></label>
          <Button disabled={validate.isPending || upload.isPending} onClick={() => validate.mutate()}>Run validation</Button></div>}
        {error && <p role="alert" className="text-danger">{error}</p>}
      </div> : <p className="mt-3 text-body text-muted-foreground">Upload and validation are unavailable for your role.</p>}
    </section>
    {uploadId && <JsonPanel title="Data lineage" path={`/api/v1/data-quality/uploads/${uploadId}/lineage`} />}
    {uploadId && <JsonPanel title="Validation history" path={`/api/v1/data-quality/uploads/${uploadId}/validations`} />}
    {runId && <><JsonPanel title="Quality score and results" path={`/api/v1/data-quality/validations/${runId}/summary`} />
      <JsonPanel title="Rejected records" path={`/api/v1/data-quality/validations/${runId}/rejected-records?limit=50&offset=0`} />
      <JsonPanel title="Exception evidence" path={`/api/v1/data-quality/validations/${runId}/exceptions?limit=50&offset=0`} /></>}
    <section className="panel p-panel"><h2>Validation rules</h2>
      {rules.isPending ? <LoadingState /> : rules.isError ? <ErrorState message={rules.error.message} retry={() => void rules.refetch()} /> :
        isObject(rules.data) && Array.isArray(rules.data.rules) ? <ul className="mt-3 divide-y text-body">{rules.data.rules.map((rule, index) =>
          <li className="py-2" key={index}>{isObject(rule) ? `${String(rule.id)} · ${String(rule.name)} · ${label(String(rule.dimension))}` : 'Invalid rule'}</li>)}</ul> :
          <ErrorState message="Invalid validation rules response." />}</section>
  </>
}

export default function DataQuality() { return <DatasetScope title="Data Quality">{(dataset, picker) =>
  <QualityContent key={dataset.id} dataset={dataset.id} picker={picker} />}</DatasetScope> }
