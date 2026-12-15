import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Select, Textarea } from '@/components/ui/fields'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { getJson, sendJson } from '@/lib/api'
import { isObject } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

const schema = z.object({ revision: z.number().int().min(1), action: z.enum(['submit', 'resubmit', 'approve', 'return', 'review_due', 'deprecate', 'retire']),
  rationale: z.string().trim().min(1).max(2000) })
export function ModelActions({ id }: { id: string }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [action, setAction] = useState('submit')
  const [rationale, setRationale] = useState('')
  const [evaluationId, setEvaluationId] = useState('')
  const [driftId, setDriftId] = useState('')
  const path = `/api/v1/model-governance/versions/${id}/card` as const
  const card = useQuery({ queryKey: ['model-action-card', id], queryFn: ({ signal }) => getJson(path, signal) })
  const evaluations = useQuery({ queryKey: ['model-action-evaluations', id], queryFn: ({ signal }) =>
    getJson(`/api/v1/model-governance/versions/${id}/evaluations`, signal) })
  const drift = useQuery({ queryKey: ['model-action-drift', id], queryFn: ({ signal }) =>
    getJson(`/api/v1/model-governance/versions/${id}/drift`, signal) })
  const state = isObject(card.data) ? card.data.state : undefined
  const options = user.role === 'auditor' ? state === 'under_review' ? ['return', 'approve', 'retire'] :
    state === 'approved' ? ['deprecate', 'review_due', 'retire'] : state === 'retired' ? [] : ['retire'] :
    state === 'experimental' ? ['submit'] : state === 'deprecated' ? ['resubmit'] : []
  const selectedAction = options.includes(action) ? action : options[0]
  const change = useMutation({ mutationFn: () => {
    if (!isObject(card.data) || typeof card.data.revision !== 'number') throw new Error('Model revision unavailable.')
    const parsed = schema.parse({ revision: card.data.revision, action: selectedAction, rationale })
    return sendJson(`/api/v1/model-governance/versions/${id}/actions`, 'POST', { ...parsed,
      ...(selectedAction === 'approve' ? { evaluation_id: z.uuid().parse(evaluationId), drift_id: z.uuid().parse(driftId) } : {}) })
  }, onSuccess: () => { setRationale(''); void cache.invalidateQueries({ queryKey: ['model-action-card', id] });
    void cache.invalidateQueries({ queryKey: ['record-detail'] }); void cache.invalidateQueries({ queryKey: ['records'] }) } })
  if (!user.permissions.includes('POST /api/v1/model-governance/versions/{version_id}/actions')) return null
  return <section className="space-y-3 border-t pt-4 text-body"><h3 className="font-semibold">Approval workflow</h3>
    {card.isPending ? <LoadingState /> : card.isError ? <p className="text-muted-foreground">Action unavailable: {card.error.message}</p> :
      isObject(card.data) ? <><p>Current state: {String(card.data.state)} · revision {String(card.data.revision)}</p>
        {!options.length ? <p className="text-muted-foreground">No lifecycle action is available for this role and state.</p> : <>
        <label className="block">Action<Select value={selectedAction} onChange={event => setAction(event.target.value)}>
          {options.map(item => <option key={item} value={item}>{item.replaceAll('_', ' ')}</option>)}</Select></label>
        {selectedAction === 'approve' && <><label className="block">Evaluation evidence<Select value={evaluationId} onChange={event => setEvaluationId(event.target.value)}>
          <option value="">Select evaluation</option>{isObject(evaluations.data) && Array.isArray(evaluations.data.items) && evaluations.data.items.filter(isObject).map(item =>
            <option key={String(item.id)} value={String(item.id)}>{String(item.evaluated_at)} · {String(item.status)}</option>)}</Select></label>
          <label className="block">Drift evidence<Select value={driftId} onChange={event => setDriftId(event.target.value)}>
            <option value="">Select monitoring run</option>{isObject(drift.data) && Array.isArray(drift.data.items) && drift.data.items.filter(isObject).map(item =>
              <option key={String(item.id)} value={String(item.id)}>{String(item.reported_at)} · {String(item.status)}</option>)}</Select></label>
          {(evaluations.isError || drift.isError) && <p className="text-danger">Approval evidence could not be loaded.</p>}</>}
        <label className="block">Rationale<Textarea maxLength={2000} value={rationale} onChange={event => setRationale(event.target.value)} /></label>
        <Button disabled={change.isPending || !rationale.trim() || (selectedAction === 'approve' && (!evaluationId || !driftId))} onClick={() => change.mutate()}>Record decision</Button>
        {change.isError && <ErrorState message={change.error.message} />}
        {change.isSuccess && <p role="status">Decision recorded.</p>}</>}</> : <ErrorState message="Invalid model card response." />}
  </section>
}
