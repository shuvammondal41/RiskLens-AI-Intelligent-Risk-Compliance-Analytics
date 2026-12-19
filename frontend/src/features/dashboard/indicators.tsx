import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/fields'
import { ErrorState, LoadingState } from '@/components/ui/states'
import { getJson } from '@/lib/api'
import { decimalLabel, queryPath } from '@/lib/data'

const currencyCode = z.string().regex(/^[A-Z]{3}$/)
const response = z.object({
  currency: currencyCode,
  items: z.array(z.object({
    code: z.string(), name: z.string(), value: z.string().nullable(), unit: z.string(),
    evaluated: z.number().int().nonnegative(), excluded: z.number().int().nonnegative(),
    numerator: z.string().nullable(), denominator: z.string().nullable(),
  })),
})

export function Indicators({ scope, userId }: { scope: Record<string, string>; userId: string }) {
  const [open, setOpen] = useState(false)
  const [currency, setCurrency] = useState('USD')
  const valid = currencyCode.safeParse(currency).success
  const path = queryPath('/api/v1/reports/indicators', { ...scope, currency })
  const report = useQuery({ queryKey: ['indicators', userId, path], enabled: open && valid,
    queryFn: async ({ signal }) => response.parse(await getJson(path, signal)) })
  return <section className="panel min-w-0 space-y-3 p-panel">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2>Procurement risk indicators</h2>
      <Button variant="outline" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? 'Hide indicators' : 'View indicators'}
      </Button>
    </div>
    {open && <>
      <label className="flex items-center gap-3 text-body">Reporting currency
        <Input className="w-24" value={currency} maxLength={3}
          onChange={event => setCurrency(event.target.value.toUpperCase())} /></label>
      <p className="text-caption text-muted-foreground">Period activity under policy KRI-1. Coverage counts use the named entity. Concentration counts vendors. All posted invoices require prior orders. Amounts may overlap with other reports.</p>
      {!valid ? <p role="alert">Enter a three-letter currency code.</p> : report.isPending ? <LoadingState /> :
        report.isError ? <ErrorState message="Could not load the indicators." retry={() => void report.refetch()} /> :
        <div className="overflow-auto"><table className="w-full text-left text-body tabular-nums">
          <thead><tr>{['Indicator', 'Value', 'Numerator / denominator', 'Evaluated', 'Excluded'].map(text =>
            <th className="px-2 py-3" key={text}>{text}</th>)}</tr></thead>
          <tbody>{report.data.items.map(row => <tr key={row.code} className="border-t">
            <th className="px-2 py-3 font-medium">{row.code} · {row.name}</th>
            <td className="whitespace-nowrap px-2">{row.value === null ? 'Unavailable' : decimalLabel(row.value) + ' ' + row.unit}</td>
            <td className="px-2">{row.denominator === null ? '—' : row.numerator + ' / ' + row.denominator}</td>
            <td className="px-2">{row.evaluated}</td><td className="px-2">{row.excluded}</td>
          </tr>)}</tbody>
        </table></div>}
    </>}
  </section>
}
