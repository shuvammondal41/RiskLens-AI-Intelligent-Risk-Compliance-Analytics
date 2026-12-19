import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Select, Textarea } from '@/components/ui/fields'
import { Drawer } from '@/components/ui/overlay'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { getJson, sendJson } from '@/lib/api'
import { isObject } from '@/lib/data'
import { useWorkspace } from '@/lib/workspace'
import { FeatureEvidence, HoldoutMetrics } from './anomaly-evidence'

const reviewSchema = z.object({ decision: z.enum(['dismissed', 'needs_information', 'escalated_for_investigation']),
  rationale: z.string().trim().min(1).max(2000) })

function Review({ runId, invoiceId }: { runId: string; invoiceId: string }) {
  const cache = useQueryClient()
  const [decision, setDecision] = useState('needs_information')
  const [rationale, setRationale] = useState('')
  const path = `/api/v1/anomalies/runs/${runId}/invoices/${invoiceId}/reviews` as const
  const prior = useQuery({ queryKey: ['anomaly-reviews', path], queryFn: ({ signal }) => getJson(path, signal) })
  const mutation = useMutation({ mutationFn: () => {
    const parsed = reviewSchema.parse({ decision, rationale })
    const previous = Array.isArray(prior.data) && isObject(prior.data[0]) ? prior.data[0].id : null
    return sendJson(path, 'POST', { ...parsed, previous_review_id: typeof previous === 'string' ? previous : null })
  }, onSuccess: () => { setRationale(''); void cache.invalidateQueries({ queryKey: ['anomaly-reviews', path] });
    void cache.invalidateQueries({ queryKey: ['anomaly-run', runId] }) } })
  return <section className="space-y-3 border-t pt-4 text-body"><h3 className="font-semibold">Human review</h3>
    {prior.isPending ? <LoadingState /> : prior.isError ? <ErrorState message={prior.error.message} retry={() => void prior.refetch()} /> : <>
      <p>{Array.isArray(prior.data) && prior.data.length ? `Latest decision: ${String((prior.data[0] as { decision: string }).decision)}` : 'No decision yet.'}</p>
      <label className="block">Decision<Select value={decision} onChange={event => setDecision(event.target.value)}>
        <option value="needs_information">Needs information</option><option value="dismissed">Dismissed</option>
        <option value="escalated_for_investigation">Escalate for investigation</option></Select></label>
      <label className="block">Rationale<Textarea required maxLength={2000} value={rationale} onChange={event => setRationale(event.target.value)} /></label>
      <Button disabled={mutation.isPending || !rationale.trim()} onClick={() => mutation.mutate()}>Record review</Button>
      {mutation.isError && <p role="alert" className="text-danger">{mutation.error.message}</p>}
      {mutation.isSuccess && <p role="status">Review recorded.</p>}
    </>}
  </section>
}

export function AnomalyDetail({ id, model, close }: { id: string; model: string; close: () => void }) {
  const { user } = useWorkspace()
  const [invoice, setInvoice] = useState('')
  const run = useQuery({ queryKey: ['anomaly-run', id], queryFn: ({ signal }) => getJson(`/api/v1/anomalies/runs/${id}`, signal) })
  const explanations = useQuery({ queryKey: ['anomaly-explanations', id], queryFn: ({ signal }) => getJson(`/api/v1/anomalies/runs/${id}/explanations`, signal) })
  const canEvaluate = user.permissions.includes('GET /api/v1/anomalies/models/{version_id}/evaluation')
  const canReview = user.permissions.includes('POST /api/v1/anomalies/runs/{run_id}/invoices/{invoice_id}/reviews')
  const evaluation = useQuery({ enabled: canEvaluate, queryKey: ['anomaly-evaluation', model], queryFn: ({ signal }) => getJson(`/api/v1/anomalies/models/${model}/evaluation`, signal) })
  const result = isObject(run.data) && isObject(run.data.result) ? run.data.result : undefined
  const ids = Array.isArray(result?.invoice_ids) ? result.invoice_ids as string[] : []
  const scores = Array.isArray(result?.scores) ? result.scores as number[] : []
  const flagged = Array.isArray(result?.flagged) ? result.flagged as boolean[] : []
  const statuses = Array.isArray(result?.review_statuses) ? result.review_statuses as string[] : []
  return <Drawer open onOpenChange={open => { if (!open) close() }} title="Anomaly scoring run" description="Recommendations require independent human review" className="max-w-xl">
    {run.isPending ? <LoadingState /> : run.isError ? <ErrorState message={run.error.message} retry={() => void run.refetch()} /> :
      <div className="space-y-5 text-body"><p>Status: {String(isObject(run.data) ? run.data.status : 'Unavailable')}</p>
        {ids.length ? <div className="overflow-auto"><table className="w-full text-left"><thead><tr><th>Invoice</th><th>Score</th><th>Flag</th><th>Review</th></tr></thead>
          <tbody>{ids.map((item, index) => <tr key={item} className="border-t"><td className="py-2">{canReview && flagged[index] === true ? <Button variant="link" onClick={() => setInvoice(item)}>{item}</Button> : item}</td>
            <td>{Number.isFinite(scores[index]) ? scores[index].toFixed(4) : 'Unavailable'}</td>
            <td>{typeof flagged[index] === 'boolean' ? (flagged[index] ? 'Flagged' : 'Not flagged') : 'Unavailable'}</td><td>{statuses[index] ?? 'Unavailable'}</td></tr>)}</tbody></table></div> :
          <p>No scored invoices available.</p>}
        {invoice && flagged[ids.indexOf(invoice)] === true && canReview && <Review key={invoice} runId={id} invoiceId={invoice} />}
        <section className="border-t pt-4"><h3 className="font-semibold">Feature explanations</h3>{explanations.isPending ? <LoadingState /> :
          explanations.isError ? <ErrorState message={explanations.error.message} /> : <FeatureEvidence payload={explanations.data} />}</section>
        <section className="border-t pt-4"><h3 className="font-semibold">Model evaluation</h3>{!canEvaluate ? <p>Evaluation unavailable for your role.</p> : evaluation.isPending ? <LoadingState /> :
          evaluation.isError ? <p className="text-muted-foreground">Evaluation unavailable: {evaluation.error.message}</p> :
            <HoldoutMetrics payload={evaluation.data} />}</section>
      </div>}
  </Drawer>
}
