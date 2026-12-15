import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Select, Textarea } from '@/components/ui/fields'
import { Drawer } from '@/components/ui/overlay'
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states'
import { getJson, sendJson } from '@/lib/api'
import { isObject } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

const rationale = z.string().trim().min(1).max(4000)
function Evidence({ id }: { id: string }) {
  const query = useQuery({ queryKey: ['finding-evidence', id], queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${id}/evidence`, signal) })
  return <section className="border-t pt-4"><h3 className="font-semibold">Evidence</h3>
    {query.isPending ? <LoadingState /> : query.isError ? <ErrorState message={query.error.message} /> :
      Array.isArray(query.data) && query.data.length ? <ul className="mt-2 space-y-2">{query.data.map((item, index) =>
        <li key={index} className="rounded-md border p-2">{isObject(item) ? `${String(item.title)} · ${String(item.kind)}` : 'Invalid evidence'}</li>)}</ul> :
        <p className="text-muted-foreground">No evidence attached.</p>}</section>
}
function Finding({ id, close }: { id: string; close: () => void }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [action, setAction] = useState(user.role === 'analyst' ? 'management_response' : 'submit')
  const [reason, setReason] = useState('')
  const today = new Date().toISOString().slice(0, 10)
  const finding = useQuery({ queryKey: ['audit-finding', id], queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${id}?as_of=${today}`, signal) })
  const responses = useQuery({ queryKey: ['audit-responses', id], queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${id}/responses`, signal) })
  const tasks = useQuery({ queryKey: ['audit-tasks', id], queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${id}/tasks?as_of=${today}`, signal) })
  const act = useMutation({ mutationFn: () => {
    if (!isObject(finding.data) || typeof finding.data.engagement_version !== 'number') throw new Error('Finding version unavailable.')
    const body = { version: finding.data.engagement_version, rationale: rationale.parse(reason) }
    return action === 'management_response' ? sendJson(`/api/v1/audits/findings/${id}/responses`, 'POST', { version: body.version, response: body.rationale }) :
      sendJson(`/api/v1/audits/findings/${id}/actions`, 'POST', { ...body, action })
  }, onSuccess: () => { setReason(''); void cache.invalidateQueries({ queryKey: ['audit-finding', id] });
    void cache.invalidateQueries({ queryKey: ['audit-responses', id] }); void cache.invalidateQueries({ queryKey: ['record-detail'] }) } })
  const options = user.role === 'analyst' ? ['management_response', 'start_remediation', 'request_validation'] :
    user.role === 'auditor' ? ['submit', 'approve', 'return_to_draft', 'return_for_remediation', 'close'] : []
  return <Drawer open title="Audit finding" description="Evidence, response and review" onOpenChange={open => { if (!open) close() }} className="max-w-xl">
    {finding.isPending ? <LoadingState /> : finding.isError ? <ErrorState message={finding.error.message} /> :
      <div className="space-y-4 text-body"><p><strong>{isObject(finding.data) ? String(finding.data.title) : id}</strong></p>
        <p>Status: {isObject(finding.data) ? String(finding.data.status) : 'Unavailable'}</p>
        <Evidence id={id} />
        <section className="border-t pt-4"><h3 className="font-semibold">Management responses</h3>
          {responses.isPending ? <LoadingState /> : responses.isError ? <ErrorState message={responses.error.message} /> :
            <pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(responses.data, null, 2)}</pre>}</section>
        <section className="border-t pt-4"><h3 className="font-semibold">Remediation tasks</h3>
          {tasks.isPending ? <LoadingState /> : tasks.isError ? <ErrorState message={tasks.error.message} /> :
            <pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(tasks.data, null, 2)}</pre>}</section>
        {options.length > 0 && <section className="space-y-2 border-t pt-4"><h3 className="font-semibold">Review workflow</h3>
          <label className="block">Action<Select value={action} onChange={event => setAction(event.target.value)}>
            {options.map(item => <option key={item} value={item}>{item.replaceAll('_', ' ')}</option>)}</Select></label>
          <label className="block">Rationale or response<Textarea maxLength={4000} value={reason} onChange={event => setReason(event.target.value)} /></label>
          <Button disabled={act.isPending || !reason.trim()} onClick={() => act.mutate()}>Record action</Button>
          {act.isError && <p role="alert" className="text-danger">{act.error.message}</p>}</section>}
      </div>}
  </Drawer>
}

export function AuditDetail({ id, close }: { id: string; close: () => void }) {
  const [findingId, setFindingId] = useState('')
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
          {Array.isArray(findings.data) && findings.data.length ? <ul>{findings.data.map((item, index) =>
            <li key={index} className="flex items-center justify-between gap-2 border-t py-2">{isObject(item) ? String(item.title) : 'Finding'}
              {isObject(item) && typeof item.id === 'string' && <Button variant="outline" onClick={() => setFindingId(item.id as string)}>Inspect</Button>}</li>)}</ul> :
            <EmptyState title="No findings" />}</div>}
    {findingId && <Finding id={findingId} close={() => setFindingId('')} />}
  </Drawer>
}
