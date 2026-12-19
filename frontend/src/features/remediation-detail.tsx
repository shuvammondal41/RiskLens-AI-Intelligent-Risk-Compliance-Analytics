import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input, Select, Textarea } from '@/components/ui/fields'
import { EvidenceSelect } from '@/features/audit-evidence'
import { ObjectView } from '@/components/object-view'
import { Drawer } from '@/components/ui/overlay'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { getJson, sendJson } from '@/lib/api'
import type { RecordRow } from '@/lib/catalog-data'
import { isObject } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

export function RemediationDetail({ row, close }: { row: RecordRow; close: () => void }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [progress, setProgress] = useState(String(row.progress ?? 0))
  const [rationale, setRationale] = useState('')
  const [evidence, setEvidence] = useState('')
  const [accepted, setAccepted] = useState('true')
  const findingId = String(row.finding_id)
  const taskId = String(row.id)
  const date = new Date().toISOString().slice(0, 10)
  const finding = useQuery({ queryKey: ['finding-for-remediation', findingId], enabled: !!row.finding_id,
    queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${findingId}?as_of=${date}`, signal) })
  const history = useQuery({ queryKey: ['remediation-tasks', findingId], enabled: !!row.finding_id,
    queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${findingId}/tasks?as_of=${date}`, signal) })
  const state = isObject(finding.data) ? finding.data.status : undefined
  const current = Array.isArray(history.data) ? history.data.filter(isObject).find(task => task.id === taskId) : undefined
  const canProgress = current && current.status !== 'completed' && state === 'remediation_in_progress' &&
    user.permissions.includes('POST /api/v1/audits/findings/{finding_id}/tasks/{task_id}/progress')
  const canVerify = current && current.status !== 'completed' && state === 'validation' &&
    user.permissions.includes('POST /api/v1/audits/findings/{finding_id}/tasks/{task_id}/verification')
  const mutation = useMutation({ mutationFn: (kind: 'progress' | 'verification') => {
    if (!isObject(finding.data) || typeof finding.data.engagement_version !== 'number') throw new Error('Finding version unavailable.')
    const common = { version: finding.data.engagement_version, rationale: z.string().trim().min(1).max(4000).parse(rationale) }
    const body = kind === 'progress' ? { ...common, progress: z.coerce.number().int().min(0).max(100).parse(progress),
      ...(Number(progress) === 100 ? { evidence_id: z.uuid().parse(evidence) } : {}) } :
      { ...common, accepted: accepted === 'true' }
    return sendJson(`/api/v1/audits/findings/${findingId}/tasks/${taskId}/${kind}`, 'POST', body)
  }, onSuccess: () => { setRationale(''); void cache.invalidateQueries({ queryKey: ['finding-for-remediation', findingId] });
    void cache.invalidateQueries({ queryKey: ['remediation-tasks', findingId] }); void cache.invalidateQueries({ queryKey: ['records'] }) } })
  return <Drawer open onOpenChange={open => { if (!open) close() }} title={String(row.finding)} description="Remediation progress and independent closure verification" className="max-w-xl">
    <div className="space-y-4 text-body"><p>{String(row.description)}</p><p>Owner: {String(row.owner_id ?? 'Unavailable')}</p>
      <p>Due: {String(row.due_date)} · {(current?.overdue ?? row.overdue) ? 'Overdue' : String(current?.status ?? row.status)}</p>
      {!row.finding_id ? <p>Detailed workflow is unavailable for this record.</p> : finding.isPending || history.isPending ? <LoadingState /> :
        finding.isError ? <ErrorState message={finding.error.message} /> : history.isError ? <ErrorState message={history.error.message} /> : <>
          <section className="border-t pt-4"><h3 className="font-semibold">Task history</h3><ObjectView value={history.data} /></section>
          {!canProgress && !canVerify && <p>No task update is available for this role and workflow state.</p>}
          {(canProgress || canVerify) &&
            <section className="space-y-3 border-t pt-4"><h3 className="font-semibold">Update task</h3>
              {canProgress &&
                <label className="block">Progress percent<Input type="number" min={0} max={100} value={progress} onChange={event => setProgress(event.target.value)} /></label>}
              {canVerify &&
                <label className="block">Verification<Select value={accepted} onChange={event => setAccepted(event.target.value)}>
                  <option value="true">Accept evidence</option><option value="false">Return for work</option></Select></label>}
              {Number(progress) === 100 && user.role === 'analyst' &&
                <EvidenceSelect id={findingId} purpose="remediation" value={evidence} onChange={setEvidence} />}
              <label className="block">Rationale<Textarea maxLength={4000} value={rationale} onChange={event => setRationale(event.target.value)} /></label>
              <div className="flex gap-2">{canProgress &&
                <Button disabled={mutation.isPending || !rationale.trim() || !progress || (Number(progress) === 100 && !evidence)} onClick={() => mutation.mutate('progress')}>Save progress</Button>}
                {canVerify &&
                  <Button disabled={mutation.isPending || !rationale.trim()} onClick={() => mutation.mutate('verification')}>Verify closure</Button>}</div>
              {mutation.isError && <p role="alert" className="text-danger">{mutation.error.message}</p>}
              {mutation.isSuccess && <p role="status">Task updated.</p>}
            </section>}
        </>}
    </div>
  </Drawer>
}
