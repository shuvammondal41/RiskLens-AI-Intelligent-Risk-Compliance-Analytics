import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input, Select, Textarea } from '@/components/ui/fields'
import { sendJson } from '@/lib/api'

const schema = z.object({ title: z.string().trim().min(1).max(200), condition: z.string().trim().min(1).max(4000), criteria: z.string().trim().min(1).max(4000),
  root_cause: z.string().trim().min(1).max(4000), business_consequence: z.string().trim().min(1).max(4000),
  exposure_basis: z.string().trim().min(1).max(4000), risk_rating: z.enum(['low', 'medium', 'high', 'critical']),
  recommendation: z.string().trim().min(1).max(4000), control_owner_id: z.uuid(), deadline: z.iso.date(),
  rationale: z.string().trim().min(1).max(4000), financial_exposure: z.string().regex(/^\d+(\.\d+)?$/).nullable(),
  exposure_currency: z.string().regex(/^[A-Z]{3}$/).nullable(), version: z.number().int().min(1) })

export function FindingForm({ engagementId, version, close }: { engagementId: string; version: number; close: () => void }) {
  const cache = useQueryClient()
  const [values, setValues] = useState<Record<string, string>>({ title: '', condition: '', criteria: '', root_cause: '', business_consequence: '',
    exposure_basis: '', risk_rating: 'medium', recommendation: '', control_owner_id: '', deadline: '', rationale: '',
    financial_exposure: '', exposure_currency: '' })
  const create = useMutation({ mutationFn: () => {
    const parsed = schema.parse({ ...values, version, financial_exposure: values.financial_exposure || null,
      exposure_currency: values.exposure_currency || null })
    if (!!parsed.financial_exposure !== !!parsed.exposure_currency) throw new Error('Amount and currency must be supplied together.')
    return sendJson(`/api/v1/audits/engagements/${engagementId}/findings`, 'POST', parsed)
  }, onSuccess: () => { void cache.invalidateQueries({ queryKey: ['audit-findings', engagementId] });
    void cache.invalidateQueries({ queryKey: ['audit-engagement', engagementId] }); close() } })
  const text = (key: string, title: string) => <label key={key} className="block">{title}<Textarea value={values[key]}
    maxLength={4000} onChange={event => setValues({ ...values, [key]: event.target.value })} /></label>
  return <section className="space-y-3 border-t pt-4 text-body"><h3 className="font-semibold">Create finding</h3>
    <label className="block">Title<Input value={values.title} maxLength={200} onChange={event => setValues({ ...values, title: event.target.value })} /></label>
    {text('condition', 'Condition')}{text('criteria', 'Criteria')}{text('root_cause', 'Root cause')}
    {text('business_consequence', 'Business consequence')}{text('exposure_basis', 'Exposure basis')}
    <label className="block">Severity<Select value={values.risk_rating} onChange={event => setValues({ ...values, risk_rating: event.target.value })}>
      {['low', 'medium', 'high', 'critical'].map(item => <option key={item} value={item}>{item}</option>)}</Select></label>
    {text('recommendation', 'Recommendation')}
    <label className="block">Control owner ID<Input value={values.control_owner_id} onChange={event => setValues({ ...values, control_owner_id: event.target.value })} /></label>
    <label className="block">Deadline<Input type="date" value={values.deadline} onChange={event => setValues({ ...values, deadline: event.target.value })} /></label>
    <label className="block">Financial exposure (optional)<Input value={values.financial_exposure} onChange={event => setValues({ ...values, financial_exposure: event.target.value })} /></label>
    <label className="block">Currency (optional)<Input maxLength={3} value={values.exposure_currency} onChange={event => setValues({ ...values, exposure_currency: event.target.value.toUpperCase() })} /></label>
    {text('rationale', 'Rationale')}
    <div className="flex gap-2"><Button disabled={create.isPending} onClick={() => create.mutate()}>Create finding</Button>
      <Button variant="outline" onClick={close}>Cancel</Button></div>
    {create.isError && <p role="alert" className="text-danger">{create.error.message}</p>}
  </section>
}
