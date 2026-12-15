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
  const path = `/api/v1/model-governance/versions/${id}/card` as const
  const card = useQuery({ queryKey: ['model-action-card', id], queryFn: ({ signal }) => getJson(path, signal) })
  const change = useMutation({ mutationFn: () => {
    if (!isObject(card.data) || typeof card.data.revision !== 'number') throw new Error('Model revision unavailable.')
    const parsed = schema.parse({ revision: card.data.revision, action, rationale })
    return sendJson(`/api/v1/model-governance/versions/${id}/actions`, 'POST', parsed)
  }, onSuccess: () => { setRationale(''); void cache.invalidateQueries({ queryKey: ['model-action-card', id] });
    void cache.invalidateQueries({ queryKey: ['record-detail'] }); void cache.invalidateQueries({ queryKey: ['records'] }) } })
  if (!user.permissions.includes('POST /api/v1/model-governance/versions/{version_id}/actions')) return null
  return <section className="space-y-3 border-t pt-4 text-body"><h3 className="font-semibold">Approval workflow</h3>
    {card.isPending ? <LoadingState /> : card.isError ? <p className="text-muted-foreground">Action unavailable: {card.error.message}</p> :
      isObject(card.data) ? <><p>Current state: {String(card.data.state)} · revision {String(card.data.revision)}</p>
        <label className="block">Action<Select value={action} onChange={event => setAction(event.target.value)}>
          {['submit', 'resubmit', 'approve', 'return', 'review_due', 'deprecate', 'retire'].map(item =>
            <option key={item} value={item}>{item.replaceAll('_', ' ')}</option>)}</Select></label>
        <label className="block">Rationale<Textarea maxLength={2000} value={rationale} onChange={event => setRationale(event.target.value)} /></label>
        <Button disabled={change.isPending || !rationale.trim()} onClick={() => change.mutate()}>Record decision</Button>
        {change.isError && <ErrorState message={change.error.message} />}
        {change.isSuccess && <p role="status">Decision recorded.</p>}</> : <ErrorState message="Invalid model card response." />}
  </section>
}
