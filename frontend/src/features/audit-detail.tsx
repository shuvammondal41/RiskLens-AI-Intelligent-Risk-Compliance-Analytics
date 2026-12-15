import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input, Select, Textarea } from '@/components/ui/fields'
import { Drawer } from '@/components/ui/overlay'
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states'
import { getJson, sendJson } from '@/lib/api'
import { isObject } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'
import { apiFetch } from '@/lib/auth'
import { FindingForm } from '@/features/finding-form'

const rationale = z.string().trim().min(1).max(4000)
function Evidence({ id }: { id: string }) {
  const [downloadError, setDownloadError] = useState('')
  const query = useQuery({ queryKey: ['finding-evidence', id], queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${id}/evidence`, signal) })
  async function download(evidenceId: string) {
    try {
      const response = await apiFetch(`/api/v1/audits/findings/${id}/evidence/${evidenceId}/content`,
        { signal: AbortSignal.timeout(20_000) })
      if (!response.ok) throw new Error(`Evidence download returned HTTP ${response.status}.`)
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = url
      link.download = `evidence-${evidenceId}`
      document.body.append(link)
      link.click()
      link.remove()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setDownloadError('')
    } catch (error) { setDownloadError(error instanceof Error ? error.message : 'Evidence download failed.') }
  }
  return <section className="border-t pt-4"><h3 className="font-semibold">Evidence</h3>
    {query.isPending ? <LoadingState /> : query.isError ? <ErrorState message={query.error.message} /> :
      Array.isArray(query.data) && query.data.length ? <ul className="mt-2 space-y-2">{query.data.map((item, index) =>
        <li key={index} className="flex items-center justify-between gap-2 rounded-md border p-2">{isObject(item) ? `${String(item.title)} · ${String(item.kind)}` : 'Invalid evidence'}
          {isObject(item) && typeof item.id === 'string' && <Button variant="outline" size="sm" onClick={() => void download(String(item.id))}>Download</Button>}</li>)}</ul> :
        <p className="text-muted-foreground">No evidence attached.</p>}
    {downloadError && <p role="alert" className="text-danger">{downloadError}</p>}
  </section>
}
function Finding({ id, close }: { id: string; close: () => void }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [action, setAction] = useState('')
  const [reason, setReason] = useState('')
  const [file, setFile] = useState<File>()
  const [purpose, setPurpose] = useState('support')
  const [taskDescription, setTaskDescription] = useState('')
  const [taskOwner, setTaskOwner] = useState('')
  const [taskDue, setTaskDue] = useState('')
  const today = new Date().toISOString().slice(0, 10)
  const finding = useQuery({ queryKey: ['audit-finding', id], queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${id}?as_of=${today}`, signal) })
  const responses = useQuery({ queryKey: ['audit-responses', id], queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${id}/responses`, signal) })
  const tasks = useQuery({ queryKey: ['audit-tasks', id], queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${id}/tasks?as_of=${today}`, signal) })
  const state = isObject(finding.data) ? finding.data.status : undefined
  const options = user.role === 'analyst' ? state === 'draft' ? ['management_response'] : state === 'approved' ? ['start_remediation'] :
    state === 'remediation_in_progress' ? ['request_validation'] : [] : user.role === 'auditor' ?
      state === 'draft' ? ['submit'] : state === 'under_review' ? ['approve', 'return_to_draft'] :
        state === 'validation' ? ['return_for_remediation', 'close'] : [] : []
  const selectedAction = options.includes(action) ? action : options[0]
  const act = useMutation({ mutationFn: () => {
    if (!isObject(finding.data) || typeof finding.data.engagement_version !== 'number') throw new Error('Finding version unavailable.')
    const body = { version: finding.data.engagement_version, rationale: rationale.parse(reason) }
    return selectedAction === 'management_response' ? sendJson(`/api/v1/audits/findings/${id}/responses`, 'POST', { version: body.version, response: body.rationale }) :
      sendJson(`/api/v1/audits/findings/${id}/actions`, 'POST', { ...body, action: selectedAction })
  }, onSuccess: () => { setReason(''); void cache.invalidateQueries({ queryKey: ['audit-finding', id] });
    void cache.invalidateQueries({ queryKey: ['audit-responses', id] }); void cache.invalidateQueries({ queryKey: ['record-detail'] }) } })
  const upload = useMutation({ mutationFn: async () => {
    if (!isObject(finding.data) || typeof finding.data.engagement_version !== 'number') throw new Error('Finding version unavailable.')
    const checked = z.custom<File>(value => value instanceof File && value.size > 0 && value.size <= 5 * 1024 * 1024 &&
      /\.(txt|csv)$/i.test(value.name), 'Choose a text or CSV file up to 5 MiB.').parse(file)
    const params = new URLSearchParams({ version: String(finding.data.engagement_version), filename: checked.name, purpose })
    const response = await apiFetch(`/api/v1/audits/findings/${id}/evidence?${params}`, { method: 'POST', body: checked,
      headers: { 'Content-Type': /\.csv$/i.test(checked.name) ? 'text/csv' : 'text/plain' }, signal: AbortSignal.timeout(30_000) })
    if (!response.ok) throw new Error(`Evidence upload returned HTTP ${response.status}.`)
    return response.json()
  }, onSuccess: () => { setFile(undefined); void cache.invalidateQueries({ queryKey: ['finding-evidence', id] });
    void cache.invalidateQueries({ queryKey: ['audit-finding', id] }) } })
  const createTask = useMutation({ mutationFn: () => {
    if (!isObject(finding.data) || typeof finding.data.engagement_version !== 'number') throw new Error('Finding version unavailable.')
    const body = z.object({ description: z.string().trim().min(1).max(4000), assigned_to_id: z.uuid(), due_date: z.iso.date() })
      .parse({ description: taskDescription, assigned_to_id: taskOwner, due_date: taskDue })
    return sendJson(`/api/v1/audits/findings/${id}/tasks`, 'POST', { ...body, version: finding.data.engagement_version })
  }, onSuccess: () => { setTaskDescription(''); void cache.invalidateQueries({ queryKey: ['audit-tasks', id] });
    void cache.invalidateQueries({ queryKey: ['audit-finding', id] }) } })
  return <Drawer open title="Audit finding" description="Evidence, response and review" onOpenChange={open => { if (!open) close() }} className="max-w-xl">
    {finding.isPending ? <LoadingState /> : finding.isError ? <ErrorState message={finding.error.message} /> :
      <div className="space-y-4 text-body"><p><strong>{isObject(finding.data) ? String(finding.data.title) : id}</strong></p>
        <p>Status: {isObject(finding.data) ? String(finding.data.status) : 'Unavailable'}</p>
        <Evidence id={id} />
        {user.permissions.includes('POST /api/v1/audits/findings/{finding_id}/evidence') && <section className="space-y-2 border-t pt-4">
          <h3 className="font-semibold">Attach evidence</h3><label className="block">Text or CSV file
            <Input type="file" accept=".txt,.csv" onChange={event => setFile(event.target.files?.[0])} /></label>
          <label className="block">Purpose<Select value={purpose} onChange={event => setPurpose(event.target.value)}>
            <option value="support">Support</option><option value="remediation">Remediation</option><option value="validation">Validation</option>
          </Select></label><Button disabled={!file || upload.isPending} onClick={() => upload.mutate()}>Upload evidence</Button>
          {upload.isError && <p role="alert" className="text-danger">{upload.error.message}</p>}</section>}
        <section className="border-t pt-4"><h3 className="font-semibold">Management responses</h3>
          {responses.isPending ? <LoadingState /> : responses.isError ? <ErrorState message={responses.error.message} /> :
            <pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(responses.data, null, 2)}</pre>}</section>
        <section className="border-t pt-4"><h3 className="font-semibold">Remediation tasks</h3>
          {tasks.isPending ? <LoadingState /> : tasks.isError ? <ErrorState message={tasks.error.message} /> :
            <pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(tasks.data, null, 2)}</pre>}</section>
        {user.permissions.includes('POST /api/v1/audits/findings/{finding_id}/tasks') && <section className="space-y-2 border-t pt-4">
          <h3 className="font-semibold">Create remediation task</h3>
          <label className="block">Description<Textarea value={taskDescription} onChange={event => setTaskDescription(event.target.value)} /></label>
          <label className="block">Owner ID<Input value={taskOwner} onChange={event => setTaskOwner(event.target.value)} /></label>
          <label className="block">Due date<Input type="date" value={taskDue} onChange={event => setTaskDue(event.target.value)} /></label>
          <Button disabled={createTask.isPending} onClick={() => createTask.mutate()}>Create task</Button>
          {createTask.isError && <p role="alert" className="text-danger">{createTask.error.message}</p>}</section>}
        {options.length > 0 && <section className="space-y-2 border-t pt-4"><h3 className="font-semibold">Review workflow</h3>
          <label className="block">Action<Select value={selectedAction} onChange={event => setAction(event.target.value)}>
            {options.map(item => <option key={item} value={item}>{item.replaceAll('_', ' ')}</option>)}</Select></label>
          <label className="block">Rationale or response<Textarea maxLength={4000} value={reason} onChange={event => setReason(event.target.value)} /></label>
          <Button disabled={act.isPending || !reason.trim()} onClick={() => act.mutate()}>Record action</Button>
          {act.isError && <p role="alert" className="text-danger">{act.error.message}</p>}</section>}
        {!options.length && <p className="text-muted-foreground">No review action is available for this role and finding state.</p>}
      </div>}
  </Drawer>
}

export function AuditDetail({ id, close }: { id: string; close: () => void }) {
  const { user } = useWorkspace()
  const [findingId, setFindingId] = useState('')
  const [creatingFinding, setCreatingFinding] = useState(false)
  const today = new Date().toISOString().slice(0, 10)
  const engagement = useQuery({ queryKey: ['audit-engagement', id], queryFn: ({ signal }) => getJson(`/api/v1/audits/engagements/${id}`, signal) })
  const findings = useQuery({ queryKey: ['audit-findings', id], queryFn: ({ signal }) =>
    getJson(`/api/v1/audits/engagements/${id}/findings?as_of=${today}&limit=100&offset=0`, signal) })
  return <Drawer open title="Audit engagement" description="Findings and review history" onOpenChange={open => { if (!open) close() }} className="max-w-xl">
    {engagement.isPending || findings.isPending ? <LoadingState /> : engagement.isError ? <ErrorState message={engagement.error.message} /> :
      findings.isError ? <ErrorState message={findings.error.message} /> :
        <div className="space-y-4 text-body"><p><strong>{isObject(engagement.data) ? String(engagement.data.title) : id}</strong></p>
          <p>Scope: {isObject(engagement.data) ? String(engagement.data.scope) : 'Unavailable'}</p>
          <h3 className="font-semibold">Findings</h3>
          {user.permissions.includes('POST /api/v1/audits/engagements/{engagement_id}/findings') &&
            <Button onClick={() => setCreatingFinding(true)}>Create finding</Button>}
          {creatingFinding && isObject(engagement.data) && typeof engagement.data.version === 'number' &&
            <FindingForm engagementId={id} version={engagement.data.version} close={() => setCreatingFinding(false)} />}
          {Array.isArray(findings.data) && findings.data.length ? <ul>{findings.data.map((item, index) =>
            <li key={index} className="flex items-center justify-between gap-2 border-t py-2">{isObject(item) ? String(item.title) : 'Finding'}
              {isObject(item) && typeof item.id === 'string' && <Button variant="outline" onClick={() => setFindingId(item.id as string)}>Inspect</Button>}</li>)}</ul> :
            <EmptyState title="No findings" />}</div>}
    {findingId && <Finding id={findingId} close={() => setFindingId('')} />}
  </Drawer>
}
