import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input, Select, Textarea } from '@/components/ui/fields'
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
  const [accepted, setAccepted] = useState('true')
  const findingId = String(row.finding_id)
  const taskId = String(row.id)
  const date = new Date().toISOString().slice(0, 10)
  const finding = useQuery({ queryKey: ['finding-for-remediation', findingId], enabled: !!row.finding_id,
    queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${findingId}?as_of=${date}`, signal) })
  const history = useQuery({ queryKey: ['remediation-tasks', findingId], enabled: !!row.finding_id,
    queryFn: ({ signal }) => getJson(`/api/v1/audits/findings/${findingId}/tasks?as_of=${date}`, signal) })
  const mutation = useMutation({ mutationFn: (kind: 'progress' | 'verification') => {
    if (!isObject(finding.data) || typeof finding.data.engagement_version !== 'number') throw new Error('Finding version unavailable.')
    const common = { version: finding.data.engagement_version, rationale: z.string().trim().min(1).max(4000).parse(rationale) }
    const body = kind === 'progress' ? { ...common, progress: z.coerce.number().int().min(0).max(100).parse(progress) } :
      { ...common, accepted: accepted === 'true' }
    return sendJson(`/api/v1/audits/findings/${findingId}/tasks/${taskId}/${kind}`, 'POST', body)
  }, onSuccess: () => { setRationale(''); void cache.invalidateQueries({ queryKey: ['finding-for-remediation', findingId] });
    void cache.invalidateQueries({ queryKey: ['remediation-tasks', findingId] }); void cache.invalidateQueries({ queryKey: ['records'] }) } })
  return <Drawer open onOpenChange={open => { if (!open) close() }} title={String(row.finding)} description="Remediation progress and independent closure verification" className="max-w-xl">
    <div className="space-y-4 text-body"><p>{String(row.description)}</p><p>Owner: {String(row.owner_id ?? 'Unavailable')}</p>
      <p>Due: {String(row.due_date)} · {row.overdue ? 'Overdue' : String(row.status)}</p>
      {!row.finding_id ? <p>Detailed workflow is unavailable for this record.</p> : finding.isPending || history.isPending ? <LoadingState /> :
        finding.isError ? <ErrorState message={finding.error.message} /> : history.isError ? <ErrorState message={history.error.message} /> : <>
          <section className="border-t pt-4"><h3 className="font-semibold">Task history</h3><pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(history.data, null, 2)}</pre></section>
          {(user.permissions.includes('POST /api/v1/audits/findings/{finding_id}/tasks/{task_id}/progress') ||
            user.permissions.includes('POST /api/v1/audits/findings/{finding_id}/tasks/{task_id}/verification')) &&
            <section className="space-y-3 border-t pt-4"><h3 className="font-semibold">Update task</h3>
              {user.permissions.includes('POST /api/v1/audits/findings/{finding_id}/tasks/{task_id}/progress') &&
                <label className="block">Progress percent<Input type="number" min={0} max={100} value={progress} onChange={event => setProgress(event.target.value)} /></label>}
              {user.permissions.includes('POST /api/v1/audits/findings/{finding_id}/tasks/{task_id}/verification') &&
                <label className="block">Verification<Select value={accepted} onChange={event => setAccepted(event.target.value)}>
                  <option value="true">Accept evidence</option><option value="false">Return for work</option></Select></label>}
              <label className="block">Rationale<Textarea maxLength={4000} value={rationale} onChange={event => setRationale(event.target.value)} /></label>
              <div className="flex gap-2">{user.permissions.includes('POST /api/v1/audits/findings/{finding_id}/tasks/{task_id}/progress') &&
                <Button disabled={mutation.isPending || !rationale.trim()} onClick={() => mutation.mutate('progress')}>Save progress</Button>}
                {user.permissions.includes('POST /api/v1/audits/findings/{finding_id}/tasks/{task_id}/verification') &&
                  <Button disabled={mutation.isPending || !rationale.trim()} onClick={() => mutation.mutate('verification')}>Verify closure</Button>}</div>
              {mutation.isError && <p role="alert" className="text-danger">{mutation.error.message}</p>}
              {mutation.isSuccess && <p role="status">Task updated.</p>}
            </section>}
        </>}
    </div>
  </Drawer>
}
