import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input, Select } from '@/components/ui/fields'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { getJson, sendJson } from '@/lib/api'
import { isObject } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'

const scoreSchema = z.object({ model_version_id: z.uuid(), invoice_id: z.uuid() })
export function AnomalyActions({ dataset }: { dataset: string }) {
  const { user } = useWorkspace()
  const cache = useQueryClient()
  const [model, setModel] = useState('')
  const [invoice, setInvoice] = useState('')
  const inventory = useQuery({ queryKey: ['models-for-scoring', user.id], queryFn: async ({ signal }) => {
    const value = await getJson('/api/v1/model-governance/models?limit=100&offset=0', signal)
    if (!isObject(value) || !Array.isArray(value.items)) throw new Error('Invalid model inventory.')
    return value.items.filter(isObject)
  } })
  const score = useMutation({ mutationFn: () => {
    const parsed = scoreSchema.parse({ model_version_id: model, invoice_id: invoice })
    return sendJson('/api/v1/anomalies/score', 'POST', { dataset_id: dataset, ...parsed, explanations: true })
  }, onSuccess: () => { setInvoice(''); void cache.invalidateQueries({ queryKey: ['records'] }) } })
  return <section className="panel p-panel"><h2>Score an invoice</h2>
    {user.permissions.includes('POST /api/v1/anomalies/score') ? inventory.isPending ? <LoadingState /> : inventory.isError ?
      <ErrorState message={inventory.error.message} retry={() => void inventory.refetch()} /> :
      <form className="mt-3 flex flex-wrap items-end gap-3 text-body" onSubmit={event => { event.preventDefault(); score.mutate() }}>
        <label>Model version<Select required value={model} onChange={event => setModel(event.target.value)}><option value="">Select approved model</option>
          {inventory.data.filter(item => item.legacy_status === 'approved').map(item =>
            <option key={String(item.version_id)} value={String(item.version_id)}>{String(item.model_name)} · v{String(item.version)}</option>)}</Select></label>
        <label>Invoice ID<Input required value={invoice} onChange={event => setInvoice(event.target.value)} placeholder="UUID" /></label>
        <Button type="submit" disabled={score.isPending || !model}>Request score</Button>
        {score.isError && <p role="alert" className="w-full text-danger">{score.error.message}</p>}
        {score.isSuccess && <p role="status" className="w-full">Scoring queued. Refresh runs to track progress.</p>}
      </form> : <p className="mt-2 text-body text-muted-foreground">Scoring is unavailable for your role.</p>}
  </section>
}
