import { useState } from 'react'
import { Download } from 'lucide-react'
import { ChartPanel } from '@/components/ui/metrics'
import { DataTable } from '@/components/ui/data-table'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/fields'
import { Drawer } from '@/components/ui/overlay'
import { audit, controls, indicators, models, retrieval } from './snapshot.json'
import pdf from '../../reports/generated/sample_executive_audit.pdf?no-inline'

const percent = (n: number) => (n * 100).toFixed(2) + '%'
const count = (n: number) => n.toLocaleString('en-US')

export function Controls() {
  const [severity, setSeverity] = useState('')
  const [selected, inspect] = useState<(typeof controls)[number]>()
  return (
    <>
      <div className="flex items-center justify-between gap-2">
        <h1>Internal controls</h1>
        <Select aria-label="Severity" value={severity} onChange={(e) => setSeverity(e.target.value)}>
          <option value="">All severities</option>
          {[...new Set(controls.map((c) => c.severity))].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </Select>
      </div>
      <p>
        Full-year persisted runs · Units vary by rule. Multiple controls can flag one obligation. Exceptions
        require review.
      </p>
      <div className="panel overflow-hidden">
        <DataTable
          caption="Control results"
          getRowId={(c) => c.code}
          data={controls.filter((c) => !severity || c.severity === severity)}
          inspect={{ label: (c) => 'Review ' + c.code, open: inspect }}
          columns={[
            { accessorKey: 'code', header: 'Rule' },
            { accessorKey: 'name', header: 'Control' },
            { accessorKey: 'severity', header: 'Severity' },
            {
              accessorKey: 'processed',
              header: 'Processed',
              cell: ({ row }) => count(row.original.processed),
            },
            { accessorKey: 'unknown', header: 'Unevaluated' },
            {
              accessorKey: 'exceptions',
              header: 'Exceptions',
              cell: ({ row }) => <strong className="text-high">{count(row.original.exceptions)}</strong>,
            },
          ]}
        />
      </div>
      <Drawer
        title={selected?.name ?? 'Control'}
        open={!!selected}
        onOpenChange={(open) => {
          if (!open) inspect(undefined)
        }}
      >
        {selected && (
          <>
            <p>
              {selected.code} · {count(selected.exceptions)} exceptions
            </p>
            <h2 className="mt-6">Recommended review</h2>
            <p>{selected.action}</p>
            {selected.code === 'RC-003' && (
              <a className="text-link mt-4 block" href="/transactions?status=missing">
                Inspect missing-order examples
              </a>
            )}
          </>
        )}
      </Drawer>
      <h2>Key risk indicators · All departments</h2>
      <div className="panel overflow-hidden">
        <DataTable
          caption="Key risk indicators"
          getRowId={(r) => r.code}
          data={indicators}
          columns={[
            { header: 'Code', accessorKey: 'code' },
            { header: 'Indicator', accessorKey: 'name' },
            {
              header: 'Evaluated',
              accessorKey: 'evaluated',
              cell: ({ row }) => count(row.original.evaluated),
            },
            {
              header: 'Result',
              accessorKey: 'value',
              enableSorting: false,
              cell: ({ row }) =>
                row.original.unit === 'USD'
                  ? Number(row.original.value).toLocaleString('en-US', {
                      style: 'currency',
                      currency: 'USD',
                      maximumFractionDigits: 4,
                    })
                  : row.original.value + '%',
            },
          ]}
        />
      </div>
    </>
  )
}

export function Evaluation() {
  const [model, setModel] = useState('xgboost')
  const chosen = models.find((m) => m.name === model)!
  return (
    <>
      <h1>AI evaluation</h1>
      <p>
        Offline research results · No live scoring or generated advice. Models have no production approval.
      </p>
      <div className="grid gap-gutter md:grid-cols-2">
        <ChartPanel
          title="Anomaly detection"
          actions={
            <Select aria-label="Model" value={model} onChange={(e) => setModel(e.target.value)}>
              {models.map((m) => (
                <option key={m.name} value={m.name}>
                  {m.name.replaceAll('_', ' ')}
                </option>
              ))}
            </Select>
          }
        >
          <p className="text-muted-foreground">Chronological holdout · {count(chosen.records)} invoices</p>
          {(['precision', 'recall', 'f1'] as const).map((k) => (
            <div key={k} className="mt-6">
              <div className="flex justify-between font-medium capitalize">
                <span>{k}</span>
                {k === 'f1' ? chosen[k].toFixed(4) : percent(chosen[k])}
              </div>
              <div className="mt-2 h-3 rounded bg-muted">
                <div className="h-full rounded bg-accent" style={{ width: percent(chosen[k]) }} />
              </div>
            </div>
          ))}
        </ChartPanel>
        <ChartPanel title="Policy retrieval">
          <p className="text-muted-foreground">
            Previously seen benchmark · {retrieval.questions} eligible queries
          </p>
          <dl className="my-4 divide-y">
            {Object.entries({
              'Macro precision@6': percent(retrieval.precision),
              'Macro recall@6': percent(retrieval.recall),
              'Relevant excerpts': retrieval.citation_correctness,
              'Valid provenance': retrieval.citation_provenance_validity,
              'Unsupported queries declined': retrieval.unsupported_evidence_abstention,
            }).map(([label, v]) => (
              <div key={label} className="flex justify-between py-2">
                <dt>{label}</dt>
                <dd className="font-semibold">{v}</dd>
              </div>
            ))}
          </dl>
          <p className="text-body text-muted-foreground">
            Generated answer correctness, groundedness and citation completeness were not measured.
          </p>
        </ChartPanel>
      </div>
    </>
  )
}
export function Audit() {
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1>Audit &amp; remediation</h1>
        <Button asChild>
          <a download="RiskLens-synthetic-audit.pdf" href={pdf}>
            <Download />
            Download audit PDF
          </a>
        </Button>
      </div>
      <p>
        Separate illustrative engagement · Accounts payable · Q1 2025 · Three posted invoices. Excluded from
        dashboard totals.
      </p>
      <div className="grid gap-gutter md:grid-cols-2">
        {Object.entries(audit).map(([title, body]) => (
          <ChartPanel key={title} title={title}>
            <p className="leading-6">{body}</p>
          </ChartPanel>
        ))}
      </div>
    </>
  )
}
