import { useState } from 'react'
import { z } from 'zod'
import { Select } from '@/components/ui/fields'
import { MetricChart } from '@/components/metric-chart'
import { isObject, label } from '@/lib/data'

const evidence = z.object({
  invoice_ids: z.array(z.string().min(1)).min(1).max(1000),
  explanations: z.object({
    method: z.string().min(1),
    output_units: z.string().min(1),
    features: z.array(z.string().min(1)).min(1),
    contributions: z.array(z.array(z.number())),
  }),
})

export function FeatureEvidence({ payload }: { payload: unknown }) {
  const [selected, select] = useState('')
  const parsed = evidence.safeParse(payload)
  if (!parsed.success) return <p>Feature contributions unavailable for this run.</p>
  const { invoice_ids: ids, explanations: detail } = parsed.data
  const { features, contributions } = detail
  if (ids.length !== contributions.length || new Set(ids).size !== ids.length ||
      new Set(features).size !== features.length || contributions.some(row => row.length !== features.length)) {
    return <p role="alert">Feature contributions do not match the scored invoices.</p>
  }
  const index = Math.max(0, ids.indexOf(selected))
  const rows = features.map((name, col) => ({ name, value: contributions[index][col] }))
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
  return <div className="mt-3 space-y-3">
    <label className="block">Explained invoice<Select value={ids[index]} onChange={event => select(event.target.value)}>
      {ids.map(id => <option key={id} value={id}>{id}</option>)}
    </Select></label>
    <p>{detail.method === 'tree_shap' ? 'Tree SHAP' : label(detail.method)} · {label(detail.output_units)}</p>
    <p className="text-caption text-muted-foreground">Ordered by absolute contribution. These values describe model behavior and cannot establish cause or fraud.</p>
    <table className="w-full text-left"><thead><tr><th>Feature</th><th className="text-right">Contribution</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.name} className="border-t"><td className="py-2">{label(row.name)}</td>
        <td className="text-right tabular-nums">{row.value.toLocaleString('en-US', { maximumSignificantDigits: 5, signDisplay: 'exceptZero' })}</td></tr>)}</tbody>
    </table>
  </div>
}

export function HoldoutMetrics({ payload }: { payload: unknown }) {
  const model = isObject(payload) && isObject(payload.metrics) ? payload.metrics.model : null
  const test = isObject(model) && isObject(model.test) ? model.test : null
  if (!test) return <p>Held-out evaluation unavailable.</p>
  const metrics = Object.fromEntries(['precision', 'recall', 'f1', 'pr_auc_average_precision', 'roc_auc', 'false_positive_rate']
    .filter(key => typeof test[key] === 'number' && Number.isFinite(test[key]))
    .map(key => [key, test[key]]))
  return <MetricChart metrics={metrics} title="Held-out model evaluation" />
}
