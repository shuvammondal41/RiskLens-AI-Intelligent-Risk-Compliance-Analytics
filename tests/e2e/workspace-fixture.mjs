// Synthetic browser fixtures only. Never imported into the application or its production build.
// The test runner supplies route grants from the Python permission module.
export function fixtureResponse(input, options, role, grants) {
  const url = new URL(input, 'http://localhost')
  const path = url.pathname.slice('/api/v1'.length)
  const answer = (data, status = 200) => ({ status, data })
  if (path === '/health') return answer({ service: 'risklens-api', status: 'ok' })
  if (path === '/auth/logout') return answer(null, 204)
  if (['/auth/login', '/auth/refresh'].includes(path)) return answer({ access_token: 'ui-test-' + role, expires_in: 300 })
  if (new Headers(options.headers).get('Authorization') !== 'Bearer ui-test-' + role) return answer({}, 401)
  const grantPath = /^\/transactions\/[^/]+$/.test(path) ? '/api/v1/transactions/{invoice_id}' : url.pathname
  if (!grants.includes((options.method || 'GET') + ' ' + grantPath)) return answer({}, 403)
  const identity = { id: 'fixture-' + role, role, permissions: grants, is_demo: true,
    display_name: 'Alex Morgan', department_id: role === 'admin' ? null : 'finance',
    department_name: role === 'admin' ? null : 'Finance' }
  const ledger = { id: '53649571-3048-45e7-a0ee-58eb5ae33a4f', name: 'Procurement · Synthetic', version: 1 }
  if (path === '/auth/me') return answer(identity)
  if (path === '/reports/datasets') return answer([ledger])
  const asOf = url.searchParams.get('end') || url.searchParams.get('as_of')
  const observed = [15, 10, 8, 4, 1, 12, 13, 7, 4, 1, 8, 9, 7, 4, 2, 5, 7, 3, 2, 1, 2, 3, 2, 1, 0]
  const cells = observed.map((count, i) => {
    const likelihood = Math.floor(i / 5) + 1
    const impact = (i % 5) + 1
    return { likelihood, impact, count, above_appetite: likelihood * impact >= 12 ? count : 0 }
  })
  const scored = observed.reduce((a, b) => a + b)
  const above = cells.reduce((a, b) => a + b.above_appetite, 0)
  const stale = 12
  if (path === '/reports/executive') return answer({
    metrics: {
      total_financial_transactions: 30, total_transaction_value: { USD: '594610.5000' },
      flagged_transactions: 2, high_risk_transactions: 1,
      estimated_financial_exposure: { USD: '19820.3500' },
      control_pass_rate: '96.00', control_failure_rate: '4.00',
      open_audit_findings: 1, overdue_remediation_actions: 1,
      average_residual_risk_score: '8.0000', critical_risks: 2,
      data_quality_score: null, model_precision: null, model_recall: null,
      compliance_assessment_coverage: '95.00',
    },
    departments: [{ id: 'finance', name: 'Finance' }],
    transaction_trend: [{ month: '2026-10', currency: 'USD', count: 30, value: '594610.5000' }],
    exposure_trend: [{ month: '2026-10', currency: 'USD', value: '19820.3500' }],
    severity_distribution: { low: 10, medium: 3, high: 2, critical: 2 },
    risk_categories: { Financial: 10, Procurement: 7 },
    department_comparison: [{ department: 'Finance', count: 17, critical: 2 }],
    control_effectiveness: { passed: 24, failed: 1 },
    recent_findings: [{ id: 'f', title: 'Duplicate invoice settlement', severity: 'high', status: 'open' }],
    overdue_remediation: [{ id: 'r', description: 'Obtain sign-off', due_date: '2026-10-01' }],
    model_performance: { precision: null, recall: null },
    heatmap: { basis: 'inherent_likelihood_and_max_impact', cells,
      unscored_or_stale: stale, legacy_without_history: 0, open_risks: scored + stale },
  })
  if (path === '/risks/heatmap') return answer({ as_of: asOf, cells, unscored_or_stale: stale,
    basis: 'inherent_likelihood_and_max_impact', legacy_without_history: 0, open_risks: scored + stale })
  if (path === '/risks/trends' || path === '/reports/risk-trends/export') {
    const start = new Date(url.searchParams.get('start'))
    const end = new Date(asOf)
    const n = (end.getUTCFullYear() - start.getUTCFullYear()) * 12 + end.getUTCMonth() - start.getUTCMonth() + 1
    const months = Array.from({ length: n }, (_, i) => {
      const k = (24 + i - n) % 12
      const scoredNow = scored - [53, 41, 45, 35, 27, 32, 23, 17, 21, 10, 6, 0][k]
      const expired = stale + [5, 4, 5, 6, 2, 3, 9, 6, 3, 0, 2, 0][k]
      const cutoff = i === n - 1 ? end : new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + i + 1, 1) - 1)
      return { month: cutoff.toISOString().slice(0, 7), as_of: cutoff.toISOString(), open_risks: scoredNow + expired,
        scored: scoredNow, unscored_or_stale: expired, above_appetite: above + [8, 12, 5, 8, 4, 3, 9, 6, 5, 1, 3, 0][k] }
    })
    return answer({ months, legacy_without_history_at_end: 0 })
  }
  const rows = [
    ['Duplicate invoice settlement', 'Financial', 'mitigating'],
    ['Unauthorized vendor bank changes', 'Fraud risk', 'open'],
    ['Incomplete goods receipt evidence', 'Operational', 'accepted'],
    ['Unapproved payment release', 'Compliance', 'open'],
    ['Purchase order splitting', 'Procurement', 'mitigating'],
  ].map(([title, category, status], i) => ({
    id: String(i), code: 'RSK-00' + (i + 1), title, category, status, review_date: '2027-01-' + (10 + i * 4),
    assessment_stale: false, escalated: i === 1,
  }))
  if (path === '/risks') return answer(rows.filter(row =>
    (!url.searchParams.get('search') || `${row.code} ${row.title}`.toLowerCase().includes(url.searchParams.get('search').toLowerCase())) &&
    (!url.searchParams.get('status') || row.status === url.searchParams.get('status')))
    .slice(Number(url.searchParams.get('offset') || 0), Number(url.searchParams.get('offset') || 0) + Number(url.searchParams.get('limit') || 50)))
  if (path === '/risk-policies') return answer([{ id: 'e89e7c77-7559-4985-87b4-b52bfe502fd5', version: 1, configuration: {} }])
  if (path === '/transactions') {
    const start = Number(url.searchParams.get('offset'))
    return answer(Array.from({ length: 30 }, (_, i) => ({ id: String(i), invoice_number: 'INV-' + (2000 + i),
      vendor: i % 2 ? 'Meridian Paper' : 'Cobalt Components', invoice_date: '2026-10-15', due_date: '2026-11-15',
      gross_amount: '19820.3500', currency: 'USD', status: 'posted' }))
      .filter(row => !url.searchParams.get('search') || `${row.invoice_number} ${row.vendor}`.toLowerCase().includes(url.searchParams.get('search').toLowerCase()))
      .slice(start, start + Number(url.searchParams.get('limit'))))
  }
  if (/^\/transactions\/[^/]+$/.test(path)) return answer({ id: path.split('/')[2], invoice_number: 'INV-2000', vendor: 'Cobalt Components',
    gross_amount: '19820.3500', currency: 'USD', status: 'posted', purchase_order: null, approvals: [], payments: [], risk_flags: [] })
  if (path === '/controls') return answer([{ code: 'RC-001', name: 'Duplicate invoice detection', operation: 'detective', severity: 'high' }])
  if (path === '/control-runs') return answer([])
  if (path === '/users') return answer([{ ...identity, email_masked: '***@example.invalid', is_active: true }])
  if (path === '/data-quality/rules') return answer({ rules: [{ id: 'DQ-001', name: 'Required fields', dimension: 'completeness' }] })
  if (path === '/model-governance/models') return answer({ items: [{ model_name: 'Invoice monitor', version: 1, version_id: 'test', algorithm: 'Isolation Forest', governance_state: 'experimental' }] })
  if (path === '/copilot/documents') return answer([{ id: 'fixture-doc', title: 'Supplier approval policy', version: 1, status: 'published', category: 'Procurement', sensitivity: 'internal' }])
  if (path === '/copilot/conversations') return answer([])
  if (path === '/audits/engagements') return answer([{ id: 'audit', code: 'AUD-001', title: 'Procurement review', start: '2026-01-01', end: '2026-12-31', status: 'active' }])
  if (path === '/audits/remediation') return answer([{ id: 'task', finding: 'Unapproved vendor', description: 'Obtain sign-off', due_date: '2027-01-01', progress: 30, severity: 'high', status: 'open' }])
  if (path === '/anomalies/runs') return answer([{ id: 'run', created_at: '2026-12-01T13:00:00Z', model_version_id: 'test', status: 'succeeded' }])
  if (path === '/audit-logs') return answer([{ id: 'event', created_at: '2026-12-01T13:00:00Z', actor_role: 'admin', action: 'identity.created', object_type: 'user', outcome: 'success' }])
  return answer({}, 404)
}
