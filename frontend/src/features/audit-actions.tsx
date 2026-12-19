import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { isObject } from '@/lib/data'
import { Input, Select, Textarea } from '@/components/ui/fields'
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

export function EngagementActions({ id, record }: { id: string; record: Record<string, unknown> }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [action, setAction] = useState('assignment')
  const [auditor, setAuditor] = useState('')
  const [reason, setReason] = useState('')
  const mutation = useMutation({
    mutationFn: () => {
      const assignment = action === 'assignment' || action === 'revoke'
      return sendJson(`/api/v1/audits/engagements/${id}/actions`, 'POST', {
        version: z.number().int().positive().parse(record.version),
        rationale: z.string().trim().min(1).max(4000).parse(reason),
        ...(assignment ? { action: 'assignment', active: action === 'assignment', auditor_id: z.uuid().parse(auditor.trim()) }
          : { action: z.enum(['activate', 'complete', 'cancel']).parse(action) }),
      })
    },
    onSuccess: async () => {
      setReason('')
      setAuditor('')
      setAction('assignment')
      await Promise.all([['audit-engagement', id], ['records']].map(queryKey => cache.invalidateQueries({ queryKey })))
    },
  })
  if (!user.permissions.includes('POST /api/v1/audits/engagements/{engagement_id}/actions')
    || (user.role !== 'admin' && record.lead_id !== user.id)
    || record.legacy || !['planned', 'active'].includes(String(record.status))) return null
  return <section className="space-y-2 border-t pt-4">
    <h3 className="font-semibold">Manage engagement</h3>
    {Array.isArray(record.assigned_auditors) && <ul>{record.assigned_auditors.filter(isObject).map(row =>
      <li className="break-all text-caption" key={String(row.id)}>{row.active ? 'Assigned' : 'Revoked'} · {String(row.id)}</li>)}</ul>}
    <label className="block">Engagement action<Select value={action} onChange={e => { setAction(e.target.value); mutation.reset() }}>
      <option value="assignment">Assign auditor</option><option value="revoke">Revoke assignment</option>
      {record.status === 'planned' ? <><option value="activate">Activate engagement</option><option value="cancel">Cancel engagement</option></>
        : <option value="complete">Complete engagement</option>}
    </Select></label>
    {['assignment', 'revoke'].includes(action) && <label className="block">Auditor ID<Input value={auditor} onChange={e => setAuditor(e.target.value)} /></label>}
    <label className="block">Engagement rationale<Textarea value={reason} maxLength={4000} onChange={e => setReason(e.target.value)} /></label>
    <Button disabled={mutation.isPending || !reason.trim()} onClick={() => mutation.mutate()}>Apply engagement action</Button>
    {mutation.isError && <p role="alert">{mutation.error.message}</p>}
    {mutation.isSuccess && <p role="status">Engagement updated.</p>}
  </section>
}
