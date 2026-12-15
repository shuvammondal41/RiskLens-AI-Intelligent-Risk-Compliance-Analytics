import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { isObject, label } from '@/lib/data'

function values(source: unknown, prefix = ''): { name: string; value: number }[] {
  if (!isObject(source)) return []
  return Object.entries(source).flatMap(([key, value]) => {
    const name = prefix ? `${prefix} · ${label(key)}` : label(key)
    if (typeof value === 'number' && Number.isFinite(value)) return [{ name, value }]
    if (typeof value === 'string' && /^-?\d+(\.\d+)?$/.test(value)) return [{ name, value: Number(value) }]
    return isObject(value) ? values(value, name) : []
  }).slice(0, 12)
}

export function MetricChart({ metrics, title }: { metrics: unknown; title: string }) {
  const rows = values(metrics)
  if (!rows.length) return <p className="text-body text-muted-foreground">No measured {title.toLowerCase()} available.</p>
  return <div className="space-y-3"><div className="h-64 w-full" aria-hidden>
    <ResponsiveContainer width="100%" height="100%" minWidth={0}>
      <BarChart data={rows} layout="vertical" margin={{ left: 12, right: 24, top: 8, bottom: 8 }}>
        <CartesianGrid horizontal={false} stroke="var(--gridline)" />
        <XAxis type="number" tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }} />
        <YAxis type="category" dataKey="name" hide />
        <Tooltip isAnimationActive={false} contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)' }} />
        <Bar dataKey="value" fill="var(--chart-blue)" isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  </div><table className="w-full text-left text-body"><caption className="sr-only">{title} values</caption><thead><tr><th>Metric</th><th className="text-right">Value</th></tr></thead>
      <tbody>{rows.map(item => <tr key={item.name} className="border-t"><th className="py-2 font-normal">{item.name}</th>
        <td className="text-right tabular-nums">{item.value}</td></tr>)}</tbody></table></div>
}
