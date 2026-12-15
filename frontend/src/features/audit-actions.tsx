import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input, Textarea } from '@/components/ui/fields'
import { Dialog } from '@/components/ui/overlay'
import { sendJson } from '@/lib/api'
import { useWorkspace } from '@/lib/workspace'

const engagement = z.object({ dataset_id: z.uuid(), department_id: z.uuid(), lead_id: z.uuid(),
  code: z.string().regex(/^[A-Z0-9][A-Z0-9_-]*$/).max(40), title: z.string().trim().min(1).max(200),
  scope: z.string().trim().min(1).max(4000), objectives: z.string().trim().min(1).max(4000),
  business_processes: z.array(z.string().trim().min(1).max(160)).min(1).max(20),
  period_start: z.iso.date(), period_end: z.iso.date(), rationale: z.string().trim().min(1).max(4000) })

export function AuditCreate({ dataset, close }: { dataset: string; close: () => void }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [values, setValues] = useState<Record<string, string>>({ code: '', title: '', department_id: user.department_id ?? '',
    lead_id: user.role === 'auditor' ? user.id : '', scope: '', objectives: '', business_processes: '',
    period_start: '', period_end: '', rationale: '' })
  const save = useMutation({ mutationFn: () => {
    const checked = engagement.safeParse({ ...values, dataset_id: dataset,
      business_processes: values.business_processes.split(',').map(item => item.trim()).filter(Boolean) })
    if (!checked.success || values.period_start > values.period_end) throw new Error(checked.success ? 'End date must follow start date.' :
      `${checked.error.issues[0].path.join('.')}: ${checked.error.issues[0].message}`)
    return sendJson('/api/v1/audits/engagements', 'POST', checked.data)
  }, onSuccess: () => { void cache.invalidateQueries({ queryKey: ['records'] }); close() } })
  const field = (key: string, title: string, area = false) => <label key={key} className="flex flex-col gap-1 text-body">{title}
    {area ? <Textarea maxLength={4000} value={values[key]} onChange={event => setValues({ ...values, [key]: event.target.value })} /> :
      <Input type={key.startsWith('period_') ? 'date' : 'text'} value={values[key]} onChange={event => setValues({ ...values, [key]: event.target.value })} />}</label>
  return <Dialog open onOpenChange={open => { if (!open) close() }} title="Create audit engagement" description="Engagement scope and lead are checked by the backend" className="max-w-2xl">
    <form className="grid gap-3 sm:grid-cols-2" onSubmit={event => { event.preventDefault(); save.mutate() }}>
      {field('code', 'Engagement code')}{field('title', 'Title')}{field('department_id', 'Department ID')}{field('lead_id', 'Lead auditor ID')}
      {field('period_start', 'Period start')}{field('period_end', 'Period end')}
      {field('business_processes', 'Business processes (comma separated)')}{field('scope', 'Scope', true)}
      {field('objectives', 'Objectives', true)}{field('rationale', 'Rationale', true)}
      {save.isError && <p role="alert" className="text-danger sm:col-span-2">{save.error.message}</p>}
      <Button type="submit" disabled={save.isPending} className="sm:col-span-2">Create engagement</Button>
    </form>
  </Dialog>
}
