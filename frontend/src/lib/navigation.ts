import {
  BookOpenText, BotMessageSquare, Boxes, ChartNoAxesCombined, ClipboardCheck, FileChartColumn,
  FileClock, Grid3X3, LayoutDashboard, ListChecks, ListTree, ReceiptText, ScanSearch,
  Settings2, ShieldCheck, UsersRound, type LucideIcon,
} from 'lucide-react'
import type { Identity } from './auth'

export const groups = ['Overview', 'Risk Intelligence', 'Risk Management', 'AI & Compliance', 'Administration'] as const
type Grant = `${'GET' | 'POST'} /api/v1/${string}`
type Item = { path: string; title: string; group: typeof groups[number]; icon: LucideIcon; grants: Grant[] }

const datasets = 'GET /api/v1/reports/datasets'
const trends = 'GET /api/v1/risks/trends'
const heatmap = 'GET /api/v1/risks/heatmap'
const documents = 'GET /api/v1/copilot/documents'

export const destinations = [
  { group: 'Overview', path: '/', title: 'Executive Dashboard', icon: LayoutDashboard, grants: [datasets, trends, heatmap, 'GET /api/v1/reports/executive'] },
  { group: 'Risk Intelligence', path: '/transactions', title: 'Transactions', icon: ReceiptText, grants: [datasets, 'GET /api/v1/transactions'] },
  { group: 'Risk Intelligence', path: '/anomalies', title: 'Anomaly Detection', icon: ScanSearch, grants: [datasets, 'GET /api/v1/anomalies/runs'] },
  { group: 'Risk Intelligence', path: '/controls', title: 'Internal Controls', icon: ShieldCheck, grants: ['GET /api/v1/controls'] },
  { group: 'Risk Intelligence', path: '/data-quality', title: 'Data Quality', icon: ChartNoAxesCombined, grants: ['GET /api/v1/data-quality/rules'] },
  { group: 'Risk Management', path: '/risks', title: 'Risk Register', icon: ListTree, grants: [datasets, 'GET /api/v1/risks'] },
  { group: 'Risk Management', path: '/heatmap', title: 'Risk Heatmap', icon: Grid3X3, grants: [datasets, heatmap] },
  { group: 'Risk Management', path: '/audits', title: 'Audit Management', icon: ClipboardCheck, grants: [datasets, 'GET /api/v1/audits/engagements'] },
  { group: 'Risk Management', path: '/remediation', title: 'Remediation', icon: ListChecks, grants: [datasets, 'GET /api/v1/audits/remediation'] },
  { group: 'AI & Compliance', path: '/copilot', title: 'Compliance Copilot', icon: BotMessageSquare, grants: [documents, 'POST /api/v1/copilot/questions'] },
  { group: 'AI & Compliance', path: '/documents', title: 'Documents', icon: BookOpenText, grants: [documents] },
  { group: 'AI & Compliance', path: '/ai-governance', title: 'AI Governance', icon: Boxes, grants: ['GET /api/v1/model-governance/models'] },
  { group: 'Administration', path: '/reports', title: 'Reports', icon: FileChartColumn, grants: [datasets, trends] },
  { group: 'Administration', path: '/users', title: 'Users', icon: UsersRound, grants: ['GET /api/v1/users'] },
  { group: 'Administration', path: '/audit-logs', title: 'Audit Logs', icon: FileClock, grants: ['GET /api/v1/audit-logs'] },
  { group: 'Administration', path: '/settings', title: 'Settings', icon: Settings2, grants: ['GET /api/v1/auth/me'] },
] as const satisfies readonly Item[]

export type Destination = typeof destinations[number]
export type Path = Destination['path']
export function permitted(user: Identity, item: Destination) {
  return item.grants.every(grant => user.permissions.includes(grant))
}
export function navigationFor(user: Identity) {
  return destinations.filter(item => permitted(user, item))
}
export function pageInfo(pathname: string, user?: Identity) {
  const path = pathname.toLowerCase().replace(/\/+$/, '') || '/'
  if (path === '/status') return { group: 'Workspace', title: 'System status' }
  if (path === '/sign-in' || !user) return { group: 'Account', title: 'Sign in' }
  const item = destinations.find(entry => entry.path === path)
  if (!item) return { group: 'Workspace', title: 'Page not found' }
  if (!permitted(user, item)) return { group: 'Workspace', title: 'Access restricted' }
  return { group: item.group, title: item.title }
}
export function returnPath(state: unknown, user: Identity): Path {
  const from = state && typeof state === 'object' && 'from' in state ? state.from : null
  const available = navigationFor(user)
  return available.find(item => item.path === from)?.path ?? available[0]?.path ?? '/settings'
}
