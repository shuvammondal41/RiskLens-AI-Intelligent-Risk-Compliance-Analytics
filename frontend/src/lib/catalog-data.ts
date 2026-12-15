import { isObject, queryPath, type ApiPath } from './data'
import type { Path } from './navigation'

export type CatalogPage = Exclude<Path, '/' | '/reports' | '/heatmap' | '/copilot' | '/settings'>
export type RecordRow = Record<string, string | number | boolean | null>
export type Field = [key: string, title: string, format?: 'date' | 'time' | 'status' | 'money' | 'active' | 'role' | 'progress' | 'code']
export interface Catalog {
  path: ApiPath
  description: string
  columns: Field[]
  details?: Field[]
  dataset?: boolean
  id?: string
  envelope?: 'rules' | 'items'
  local?: boolean
}

export const catalog: Record<CatalogPage, Catalog> = {
  '/transactions': {
    path: '/api/v1/transactions', dataset: true,
    description: 'Invoice headers, ordered by invoice date. Amounts retain their source currency.',
    columns: [['invoice_number', 'Invoice', 'code'], ['vendor', 'Vendor'], ['invoice_date', 'Invoice date', 'date'],
      ['gross_amount', 'Gross amount', 'money'], ['status', 'Status', 'status']],
    details: [['due_date', 'Due date', 'date'], ['currency', 'Currency']],
  },
  '/anomalies': {
    path: '/api/v1/anomalies/runs', dataset: true,
    description: 'Scoring runs in your scope. Anomaly alerts require human review and do not establish fraud.',
    columns: [['id', 'Run ID', 'code'], ['created_at', 'Requested', 'time'], ['model_version_id', 'Model version', 'code'], ['status', 'Run status', 'status']],
  },
  '/controls': {
    path: '/api/v1/controls', id: 'code', local: true,
    description: 'Automated control definitions, business objectives and corrective actions.',
    columns: [['code', 'Control ID', 'code'], ['name', 'Control'], ['operation', 'Type', 'status'], ['severity', 'Severity', 'status']],
    details: [['version', 'Version'], ['objective', 'Objective'], ['risk', 'Risk'], ['action', 'Corrective action'],
      ['conclusion', 'Conclusion type'], ['evidence', 'Evidence'], ['exceptions', 'Exceptions'], ['exposure', 'Exposure basis']],
  },
  '/data-quality': {
    path: '/api/v1/data-quality/rules', local: true, envelope: 'rules',
    description: 'Validation rules grouped by data quality dimension.',
    columns: [['id', 'Rule ID', 'code'], ['name', 'Validation rule'], ['dimension', 'Dimension', 'status']],
  },
  '/risks': {
    path: '/api/v1/risks', dataset: true,
    description: 'Registered risks, ownership context and scheduled reviews.',
    columns: [['code', 'Risk ID', 'code'], ['title', 'Risk title'], ['category', 'Category'],
      ['review_date', 'Review date', 'date'], ['status', 'Status', 'status']],
    details: [['description', 'Description'], ['business_process', 'Business process'], ['root_cause', 'Root cause'],
      ['mitigation_strategy', 'Mitigation strategy'], ['assessment_stale', 'Assessment stale'],
      ['escalated', 'Escalated'], ['appetite_limit', 'Appetite limit']],
  },
  '/audits': {
    path: '/api/v1/audits/engagements', dataset: true,
    description: 'Audit engagements within your department and assignment scope.',
    columns: [['code', 'Engagement', 'code'], ['title', 'Title'], ['start', 'Period start', 'date'],
      ['end', 'Period end', 'date'], ['status', 'Status', 'status']],
    details: [['scope', 'Scope'], ['objectives', 'Objectives'], ['version', 'Version']],
  },
  '/remediation': {
    path: '/api/v1/audits/remediation', dataset: true,
    description: 'Remediation tasks in due-date order. Overdue status is evaluated against today’s UTC date.',
    columns: [['finding', 'Finding'], ['description', 'Task'], ['severity', 'Severity', 'status'],
      ['due_date', 'Due date', 'date'], ['progress', 'Progress', 'progress'], ['status', 'Status', 'status']],
    details: [['overdue', 'Overdue'], ['finding_id', 'Finding ID'], ['owner_id', 'Owner ID']],
  },
  '/documents': {
    path: '/api/v1/copilot/documents',
    description: 'Policies available to your account. Only published policies can be cited in Copilot.',
    columns: [['title', 'Document'], ['version', 'Version'], ['category', 'Category'],
      ['sensitivity', 'Sensitivity', 'status'], ['status', 'Status', 'status']],
    details: [['document_key', 'Document key'], ['external_allowed', 'External provider allowed'], ['checksum', 'Content checksum']],
  },
  '/ai-governance': {
    path: '/api/v1/model-governance/models', envelope: 'items', id: 'version_id',
    description: 'Model inventory, algorithm and governance status for each version.',
    columns: [['model_name', 'Model'], ['version', 'Version'], ['algorithm', 'Algorithm'], ['governance_state', 'Governance', 'status']],
    details: [['model_id', 'Model ID'], ['version_id', 'Version ID'], ['owner_id', 'Owner ID'], ['training_dataset_id', 'Training dataset ID']],
  },
  '/users': {
    path: '/api/v1/users',
    description: 'Account directory with masked email addresses. Account changes are managed through the administrator API.',
    columns: [['display_name', 'Name'], ['email_masked', 'Email'], ['role', 'Role', 'role'], ['is_demo', 'Demo account'], ['is_active', 'Status', 'active']],
    details: [['department_id', 'Department ID']],
  },
  '/audit-logs': {
    path: '/api/v1/audit-logs',
    description: 'Security and workflow events, most recent first. Sensitive event metadata is excluded.',
    columns: [['created_at', 'Time', 'time'], ['action', 'Action'], ['actor_role', 'Actor role', 'role'],
      ['object_type', 'Object'], ['outcome', 'Outcome', 'status']],
    details: [['request_id', 'Request ID']],
  },
}

export const pageSize = 25

export function listPath(def: Catalog, dataset: string | undefined, offset: number, today: string, limit = pageSize + 1,
  search?: string, status?: string) {
  if (def.dataset && !dataset) throw new Error('Select a dataset before loading records.')
  return queryPath(def.path, {
    ...(def.dataset && dataset ? { dataset_id: dataset } : {}),
    ...(def.path === '/api/v1/audits/remediation' ? { as_of: today } : {}),
    ...(def.path === '/api/v1/risks' && search ? { search } : {}),
    ...(def.path === '/api/v1/risks' && status ? { status } : {}),
    ...(def.local ? {} : { limit, offset }),
  })
}

export function decodeRecords(def: Catalog, data: unknown): RecordRow[] {
  const list: unknown = def.envelope && isObject(data) ? data[def.envelope] : data
  if (!Array.isArray(list)) throw new Error('The API returned an invalid record list.')
  const identity = def.id ?? 'id'
  const fields = [identity, ...[...def.columns, ...(def.details ?? [])].map(([key]) => key)]
  const ids = new Set<string>()
  return list.map((item: unknown) => {
    if (!isObject(item) || typeof item[identity] !== 'string' || !item[identity] || ids.has(item[identity]) ||
        item[def.columns[0][0]] == null) throw new Error('The response contains an invalid record.')
    ids.add(item[identity])
    const row: RecordRow = {}
    for (const key of fields) {
      const value = item[key]
      if (value == null || typeof value === 'boolean' || typeof value === 'string' || typeof value === 'number') row[key] = value ?? null
      else throw new Error('The response contains an unsupported field.')
    }
    if (def.path === '/api/v1/transactions' && (typeof row.gross_amount !== 'string' ||
        !/^-?\d+(\.\d+)?$/.test(row.gross_amount) || typeof row.currency !== 'string')) throw new Error('The invoice amount or currency is missing.')
    return row
  })
}
