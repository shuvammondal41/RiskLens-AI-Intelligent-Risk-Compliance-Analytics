import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input, Select } from '@/components/ui/fields'
import { apiFetch } from '@/lib/auth'
import { getJson, sendJson } from '@/lib/api'
import { isObject } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

const document = z.object({ key: z.string().regex(/^[a-zA-Z0-9_.-]+$/).max(160), title: z.string().trim().min(1).max(200),
  version: z.coerce.number().int().min(1), sensitivity: z.enum(['synthetic', 'internal', 'restricted']),
  file: z.custom<File>(value => value instanceof File && value.size > 0 && value.size <= 5 * 1024 * 1024 && /\.(pdf|txt)$/i.test(value.name),
    'Choose a PDF or text file up to 5 MiB.') })

export function DocumentUpload() {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [key, setKey] = useState('')
  const [title, setTitle] = useState('')
  const [version, setVersion] = useState('1')
  const [sensitivity, setSensitivity] = useState('internal')
  const [file, setFile] = useState<File>()
  const upload = useMutation({ mutationFn: async () => {
    const parsed = document.parse({ key, title, version, sensitivity, file })
    const params = new URLSearchParams({ filename: parsed.file.name, document_key: parsed.key, title: parsed.title,
      version: String(parsed.version), sensitivity: parsed.sensitivity, roles: 'admin' })
    const path = `/api/v1/copilot/documents?${params}` as const
    const response = await apiFetch(path, { method: 'POST', body: parsed.file,
      headers: { 'Content-Type': /\.pdf$/i.test(parsed.file.name) ? 'application/pdf' : 'text/plain' }, signal: AbortSignal.timeout(30_000) })
    if (!response.ok) throw new Error(`Document upload failed: HTTP ${response.status}.`)
    const result: unknown = await response.json()
    if (!isObject(result) || typeof result.id !== 'string') throw new Error('Invalid upload response.')
    return result.id
  }, onSuccess: () => { void cache.invalidateQueries({ queryKey: ['records'] }) } })
  if (!user.permissions.includes('POST /api/v1/copilot/documents')) return null
  return <section className="panel p-panel"><h2>Upload policy document</h2>
    <form className="mt-3 grid gap-3 text-body sm:grid-cols-2" onSubmit={event => { event.preventDefault(); upload.mutate() }}>
      <label>Document key<Input required value={key} maxLength={160} onChange={event => setKey(event.target.value)} /></label>
      <label>Title<Input required value={title} maxLength={200} onChange={event => setTitle(event.target.value)} /></label>
      <label>Version<Input required type="number" min={1} value={version} onChange={event => setVersion(event.target.value)} /></label>
      <label>Sensitivity<Select value={sensitivity} onChange={event => setSensitivity(event.target.value)}>
        <option value="synthetic">Synthetic</option><option value="internal">Internal</option><option value="restricted">Restricted</option>
      </Select></label>
      <label className="sm:col-span-2">PDF or text file<Input required type="file" accept=".pdf,.txt" onChange={event => setFile(event.target.files?.[0])} /></label>
      <Button type="submit" disabled={upload.isPending} className="sm:col-span-2">Upload</Button>
      {upload.isError && <p role="alert" className="text-danger sm:col-span-2">{upload.error.message}</p>}
      {upload.isSuccess && <p role="status" className="sm:col-span-2">Document staged. Open it to review indexing status.</p>}
    </form>
  </section>
}

export function DocumentIndex({ id, status }: { id: string; status: string }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const index = useMutation({ mutationFn: () => sendJson(`/api/v1/copilot/documents/${id}/index`, 'POST', { use_external: false }),
    onSuccess: () => { void cache.invalidateQueries({ queryKey: ['records'] }) } })
  if (!user.permissions.includes('POST /api/v1/copilot/documents/{document_id}/index')) return null
  return <div className="space-y-2"><p className="text-body">Indexing status: {status}</p>
    {status !== 'published' && <Button disabled={index.isPending} onClick={() => index.mutate()}>Index document</Button>}
    {index.isError && <p role="alert" className="text-danger">{index.error.message}</p>}
    {index.isSuccess && <p role="status">Index request completed. Refresh to see the latest status.</p>}
  </div>
}

export function DocumentAccess({ id }: { id: string }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [selection, setSelection] = useState<string[] | null>(null)
  const source = useQuery({ queryKey: ['document-access', id], enabled: user.permissions.includes('PUT /api/v1/copilot/documents/{document_id}/access'), queryFn: ({ signal }) =>
    getJson(`/api/v1/copilot/documents/${id}/source`, signal) })
  const current = isObject(source.data) && Array.isArray(source.data.roles) ? source.data.roles.filter((role): role is string => typeof role === 'string') : []
  const roles = selection ?? current
  const update = useMutation({ mutationFn: () => sendJson(`/api/v1/copilot/documents/${id}/access`, 'PUT',
    { roles: z.array(z.enum(['admin', 'analyst', 'auditor'])).min(1).parse(['admin', ...roles.filter(role => role !== 'admin')]) }),
    onSuccess: () => { setSelection(null); void cache.invalidateQueries({ queryKey: ['document-access', id] }) } })
  if (!user.permissions.includes('PUT /api/v1/copilot/documents/{document_id}/access')) return null
  return <section className="space-y-3 border-t pt-4 text-body"><h3 className="font-semibold">Authorized roles</h3>
    {source.isPending ? <p>Loading document access…</p> : source.isError ? <p role="alert">{source.error.message}</p> : <>
      {(['admin', 'analyst', 'auditor'] as const).map(role => <label key={role} className="flex items-center gap-2">
        <input type="checkbox" checked={role === 'admin' || roles.includes(role)} disabled={role === 'admin'}
          onChange={event => setSelection(event.target.checked ? [...roles, role] : roles.filter(item => item !== role))} />{role}</label>)}
      <Button disabled={update.isPending || selection === null} onClick={() => update.mutate()}>Save access</Button>
      {update.isError && <p role="alert" className="text-danger">{update.error.message}</p>}
      {update.isSuccess && <p role="status">Access updated.</p>}
    </>}
  </section>
}
