import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input, Select, Textarea } from '@/components/ui/fields'
import { sendJson } from '@/lib/api'
import { isObject } from '@/lib/data'

const level = z.coerce.number().int().min(1).max(5)
const schema = z.object({ likelihood: level, financial_impact: level, operational_impact: level,
  effectiveness: z.string().regex(/^\d+(\.\d+)?$/).refine(value => Number(value) <= 1, 'Use a value from 0 to 1.'),
  rationale: z.string().trim().min(1).max(4000) })

export function RiskAssessment({ id, risk }: { id: string; risk: unknown }) {
  const cache = useQueryClient()
  const [likelihood, setLikelihood] = useState('1')
  const [financial, setFinancial] = useState('1')
  const [operational, setOperational] = useState('1')
  const [effectiveness, setEffectiveness] = useState('0')
  const [rationale, setRationale] = useState('')
  const assess = useMutation({ mutationFn: () => {
    if (!isObject(risk) || typeof risk.lock_version !== 'number') throw new Error('Risk version unavailable.')
    const parsed = schema.parse({ likelihood, financial_impact: financial, operational_impact: operational, effectiveness, rationale })
    return sendJson(`/api/v1/risks/${id}/assessments`, 'POST', { ...parsed, version: risk.lock_version })
  }, onSuccess: () => { setRationale(''); void cache.invalidateQueries({ queryKey: ['risk-edit', id] });
    void cache.invalidateQueries({ queryKey: ['record-detail'] }); void cache.invalidateQueries({ queryKey: ['records'] }) } })
  const select = (title: string, value: string, setter: (value: string) => void) => <label className="block">{title}
    <Select value={value} onChange={event => setter(event.target.value)}>{[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>{n}</option>)}</Select></label>
  return <section className="space-y-3 border-t pt-4 text-body"><h3 className="font-semibold">Assess risk</h3>
    {select('Likelihood', likelihood, setLikelihood)}{select('Financial impact', financial, setFinancial)}
    {select('Operational impact', operational, setOperational)}
    <label className="block">Control effectiveness<Input type="text" value={effectiveness} onChange={event => setEffectiveness(event.target.value)} /></label>
    <label className="block">Rationale<Textarea value={rationale} maxLength={4000} onChange={event => setRationale(event.target.value)} /></label>
    <Button disabled={assess.isPending || !rationale.trim()} onClick={() => assess.mutate()}>Record assessment</Button>
    {assess.isError && <p role="alert" className="text-danger">{assess.error.message}</p>}
    {assess.isSuccess && <p role="status">Assessment recorded. Previous snapshots remain in history.</p>}
  </section>
}
