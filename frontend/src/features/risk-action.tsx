import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Select, Textarea } from '@/components/ui/fields'
import { sendJson } from '@/lib/api'
import { isObject } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

const schema = z.object({ action: z.enum(['review', 'accept', 'escalate', 'mitigate', 'close', 'reopen']),
  rationale: z.string().trim().min(1).max(4000) })
export function RiskAction({ id, risk }: { id: string; risk: unknown }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const state = isObject(risk) ? risk.status : undefined
  const options = user.role === 'auditor' ? state === 'closed' ? [] : state === 'mitigating' || state === 'accepted' ?
    ['review', 'accept', 'close'] : ['review', 'accept'] : state === 'closed' ? ['reopen'] : ['escalate', 'mitigate']
  const [action, setAction] = useState('')
  const selectedAction = options.includes(action) ? action : options[0]
  const [rationale, setRationale] = useState('')
  const change = useMutation({ mutationFn: () => {
    if (!isObject(risk) || typeof risk.lock_version !== 'number') throw new Error('Risk version unavailable.')
    return sendJson(`/api/v1/risks/${id}/actions`, 'POST', { ...schema.parse({ action: selectedAction, rationale }), version: risk.lock_version })
  }, onSuccess: () => { setRationale(''); void cache.invalidateQueries({ queryKey: ['risk-edit', id] });
    void cache.invalidateQueries({ queryKey: ['record-detail'] }); void cache.invalidateQueries({ queryKey: ['records'] }) } })
  return <section className="space-y-3 border-t pt-4 text-body"><h3 className="font-semibold">Mitigation and decision</h3>
    {!options.length ? <p className="text-muted-foreground">No action is available for this role and state.</p> : <>
    <label className="block">Action<Select value={selectedAction} onChange={event => setAction(event.target.value)}>
      {options.map(item => <option key={item} value={item}>{item}</option>)}</Select></label>
    <label className="block">Rationale<Textarea maxLength={4000} value={rationale} onChange={event => setRationale(event.target.value)} /></label>
    <Button disabled={change.isPending || !rationale.trim()} onClick={() => change.mutate()}>Record action</Button>
    {change.isError && <p role="alert" className="text-danger">{change.error.message}</p>}
    {change.isSuccess && <p role="status">Action recorded.</p>}</>}
  </section>
}
