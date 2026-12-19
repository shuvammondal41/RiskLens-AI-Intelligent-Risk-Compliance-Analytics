import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input, Select, Textarea } from '@/components/ui/fields'
import { Dialog } from '@/components/ui/overlay'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { getJson, sendJson } from '@/lib/api'
import { isObject } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

const profile = z.object({ title: z.string().trim().min(1).max(200), description: z.string().trim().min(1).max(4000),
  category: z.string().trim().min(1).max(40), business_process: z.string().trim().min(1).max(160), owner_id: z.uuid(),
  root_cause: z.string().trim().min(1).max(4000), mitigation_strategy: z.string().max(4000), review_date: z.iso.date(),
  policy_id: z.uuid(), appetite_limit: z.string().regex(/^\d+(\.\d+)?$/).nullable(),
  rationale: z.string().trim().min(1).max(4000) })
const creation = profile.extend({ code: z.string().regex(/^[A-Z0-9][A-Z0-9_-]*$/).max(40), department_id: z.uuid(), dataset_id: z.uuid() })
type Values = Record<string, string>

export function RiskForm({ dataset, row, close }: { dataset: string; row?: Record<string, unknown>; close: () => void }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [values, setValues] = useState<Values>(() => Object.fromEntries([
    'code', 'title', 'description', 'category', 'business_process', 'owner_id', 'root_cause',
    'mitigation_strategy', 'review_date', 'policy_id', 'appetite_limit', 'department_id', 'rationale',
  ].map(key => [key, String(row?.[key] ?? (key === 'owner_id' && user.role === 'analyst' ? user.id :
    key === 'department_id' ? user.department_id ?? '' : ''))])))
  const [error, setError] = useState('')
  const policies = useQuery({ queryKey: ['risk-policies'], queryFn: async ({ signal }) => {
    const result = await getJson('/api/v1/risk-policies?limit=100&offset=0', signal)
    if (!Array.isArray(result) || !result.every(isObject)) throw new Error('Invalid risk policy list.')
    return result
  } })
  const policy = policies.data?.find(item => item.id === values.policy_id)
  const categories = isObject(policy?.configuration) ? policy.configuration.categories : undefined
  const save = useMutation({ mutationFn: async () => {
    const checked = (row ? profile : creation).safeParse({ ...values, appetite_limit: values.appetite_limit || null, dataset_id: dataset })
    if (!checked.success) throw new Error(checked.error.issues[0].path.join('.') + ': ' + checked.error.issues[0].message)
    return row ? sendJson(`/api/v1/risks/${String(row.id)}`, 'PUT', { ...checked.data, version: row.lock_version }) :
      sendJson('/api/v1/risks', 'POST', checked.data)
  }, onSuccess: () => { void cache.invalidateQueries({ queryKey: ['records'] })
    if (row) {
      void cache.invalidateQueries({ queryKey: ['risk-edit', row.id] })
      void cache.invalidateQueries({ queryKey: ['record-detail'] })
    }
    close() }, onError: e => setError(e.message) })
  const field = (key: string, title: string, area = false) => <label className="flex flex-col gap-1 text-body" key={key}>{title}
    {area ? <Textarea value={values[key]} maxLength={4000} onChange={event => setValues({ ...values, [key]: event.target.value })} /> :
      <Input value={values[key]} onChange={event => setValues({ ...values, [key]: event.target.value })}
        type={key === 'review_date' ? 'date' : 'text'} />}</label>
  return <Dialog open onOpenChange={open => { if (!open) close() }} title={row ? 'Edit risk' : 'Create risk'} description="The backend verifies ownership, scope and version" className="max-w-2xl">
    {policies.isPending ? <LoadingState /> : policies.isError ? <ErrorState message={policies.error.message} retry={() => void policies.refetch()} /> :
      !policies.data.length ? <p role="status">Risk creation is unavailable until an administrator registers a risk policy.</p> :
      <form className="grid gap-3 sm:grid-cols-2" onSubmit={event => { event.preventDefault(); save.mutate() }}>
        {!row && field('code', 'Risk code')}{field('title', 'Title')}{isObject(categories) ?
          <label>Category<Select value={values.category} onChange={event => setValues({ ...values, category: event.target.value })}>
            <option value="">Select category</option>{Object.entries(categories).map(([key, title]) =>
              <option key={key} value={key}>{String(title)}</option>)}</Select></label> : field('category', 'Category')}
        {field('business_process', 'Business process')}{field('owner_id', 'Owner ID')}
        {!row && field('department_id', 'Department ID')}
        <label className="flex flex-col gap-1 text-body">Risk policy<Select value={values.policy_id} onChange={event => setValues({ ...values, policy_id: event.target.value })}>
          <option value="">Select policy</option>{policies.data.map(item => <option key={String(item.id)} value={String(item.id)}>Version {String(item.version)}</option>)}
        </Select></label>
        {field('review_date', 'Review date')}{field('appetite_limit', 'Appetite limit (optional)')}
        {field('description', 'Description', true)}{field('root_cause', 'Root cause', true)}
        {field('mitigation_strategy', 'Mitigation strategy', true)}{field('rationale', 'Rationale', true)}
        {error && <p role="alert" className="text-danger sm:col-span-2">{error}</p>}
        <Button type="submit" disabled={save.isPending} className="sm:col-span-2">{row ? 'Save changes' : 'Create risk'}</Button>
      </form>}
  </Dialog>
}
