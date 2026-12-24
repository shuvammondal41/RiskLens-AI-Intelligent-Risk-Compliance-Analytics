# RiskLens AI application shell

The workspace gives analysts a consistent way to inspect procure-to-pay risk, move between evidence sources and read reports. Start at [the local application](http://localhost:5173/) after [starting the services](development.md). Use an account created by an administrator or the [explicit development seed](../README.md#start-a-local-demonstration). A new account can have no reportable data. Seeding identities does not populate risks or invoices.

**Preview images use synthetic browser fixtures.** They demonstrate interface behavior only. The application has no fixture switch, client-side role picker or fallback dashboard values.

[Desktop dashboard](screenshots/dashboard-fixture.png) · [Dark theme](screenshots/dashboard-dark-fixture.png) · [Mobile dashboard](screenshots/mobile-fixture.png) · [Navigation drawer](screenshots/mobile-navigation-fixture.png) · [Sign in](screenshots/sign-in.png)

## Working in the shell

- Follow a link or press **Ctrl+K / ⌘K** to search permitted page names. Use the arrow keys and Enter to navigate. Escape closes dialogs and the mobile drawer. A skip link moves focus directly into the workspace.
- At 1024 CSS pixels and wider, collapse the sidebar to an icon rail. At smaller widths, open the focus-contained navigation drawer. The avatar opens the account menu with profile details, settings, system status and sign-out.
- Choose a ready dataset for scoped pages. The selection is held in memory across pages and cleared with the session. The picker starts with the most recently completed visible dataset and can request more. A departmental user may see fewer datasets than an administrator.
- Select a reporting period of 3, 6, 12 or 24 calendar months, including the current partial month in UTC. Refresh advances the cutoff. **View data** opens a table of the trend values. The heatmap has one keyboard tab stop. Arrow keys move between cells and Enter or Space opens the counts for the selected likelihood and impact.
- In a list, search and sort the **current page**. Open a row’s details for complete text. Larger lists retrieve up to 26 records to display 25 and determine whether another page exists. Small rule catalogs are loaded together. Below 640 CSS pixels the records become labeled lists with a sort selector. Ordering by monetary amount is disabled across currencies. Currency and the exact decimal string travel together.
- The API connection indicator reflects the public health request. It cannot establish database readiness or successful authorization. The public `/status` page supports retry and the public `/sign-in` page provides account help. Password changes and account creation are administrator operations.

## Navigation and scope

The route registry in [navigation.ts](../frontend/src/lib/navigation.ts) drives sidebar groups, search, breadcrumbs and protected destinations. Each link requires all its method/path grants from `GET /api/v1/auth/me`. The following table summarizes current access. Server checks can narrow it further by department, dataset, record ownership, document access or audit assignment.

| Group | Destination | URL | Available view | Current roles |
| --- | --- | --- | --- | --- |
| Overview | Executive Dashboard | `/` | Risk counts, trends, heatmap and permitted register preview | All |
| Risk Intelligence | Transactions | `/transactions` | Invoice headers and original currency amounts | Admin, analyst, auditor |
| Risk Intelligence | Anomaly Detection | `/anomalies` | Scoring runs and model version references | Admin, analyst, auditor |
| Risk Intelligence | Internal Controls | `/controls` | Control catalog, objectives and evidence descriptions | Admin, analyst, auditor |
| Risk Intelligence | Data Quality | `/data-quality` | Validation rules by dimension | Admin, analyst, auditor |
| Risk Management | Risk Register | `/risks` | Risk profiles, review dates and status | Admin, analyst, auditor |
| Risk Management | Risk Heatmap | `/heatmap` | 5×5 inherent score matrix and cell detail | All |
| Risk Management | Audit Management | `/audits` | Visible audit engagements | Admin, analyst, auditor |
| Risk Management | Remediation | `/remediation` | Scoped tasks, progress, deadlines and overdue status | Admin, analyst, auditor |
| AI & Compliance | Compliance Copilot | `/copilot` | Ask against authorized policies and inspect citations | Admin, analyst, auditor |
| AI & Compliance | Documents | `/documents` | Visible policy metadata | Admin, analyst, auditor |
| AI & Compliance | AI Governance | `/ai-governance` | Model inventory, versions and lifecycle states | Admin, analyst, auditor |
| Administration | Reports | `/reports` | Monthly trend chart and data table | All, with separate export grant |
| Administration | Users | `/users` | Account directory with masked email | Admin |
| Administration | Audit Logs | `/audit-logs` | Event time, role, action, type, outcome and request reference | Admin |
| Administration | Settings | `/settings` | Local display preferences | All |

This phase provides read-only views for the business catalogs. Creation, editing, uploads, workflow decisions and account administration remain in their owning APIs. Anomaly alerts require human investigation. Copilot recommendations require independent review. See the [Copilot contract](evaluation/COMPLIANCE_COPILOT.md) for retrieval and provider limitations.

## Data contract and interpretation

Risk totals come from the [ERM queries](../backend/app/modules/risk/erm/reports.py). The dashboard shows nonclosed risks, risks above appetite, unscored or stale risks and current assessments. The four figures overlap. Assessed plus unscored or stale equals open, and above appetite is a subset of assessed. The interface checks those relationships and requires 25 distinct heatmap coordinates with reconcilable totals. Empty, invalid and unavailable responses have distinct states. Legacy risks without history are disclosed separately. The register preview displays current profiles, while historical points are reconstructed from events.

Heatmap colors illustrate inherent likelihood multiplied by maximum impact in bands 1–4, 5–9, 10–14 and 15–25. The labels and counts support interpretation without color. The underlying assessment policy determines residual ratings and appetite. These dashboard measures are separate from planned K01–K15. See [RISK_METHODOLOGY.md](audit/RISK_METHODOLOGY.md).

The [reporting router](../backend/app/modules/reporting/api.py) adds six protected GET projections under `/api/v1`. List requests support `limit` of 1–100 and `offset` of 0–1,000,000.

| Path | Input and response boundary |
| --- | --- |
| `/reports/datasets` | Ready dataset ID, name and version only. Admins see all ready scopes. Other users need departmental risks, invoices or a visible engagement. Viewers require departmental risks. |
| `/transactions` | `dataset_id`. Departmental invoice headers, vendor name, dates, decimal string, currency and status. Bank and tax identifiers are excluded. |
| `/anomalies/runs` | `dataset_id`. Departmental run ID, status, model version reference and creation time. Scoring inputs and results stay in the owning service. |
| `/audits/remediation` | `dataset_id` and UTC date `as_of`. The engagement read scope applies. Analysts must own the finding or be assigned the task. Auditors need an active assignment. |
| `/audit-logs` | Administrator-only event summaries. The response excludes raw metadata, payloads and actor identifiers. |
| `/reports/risk-trends/export` | `dataset_id`, `start` and `end`. Admins, analysts and auditors only. The server rechecks scope and records the export decision before releasing aggregate JSON. The browser creates the CSV from validated months, ISO timestamps and nonnegative integer counts. |

The download is a fresh query for the selected period. It provides a monthly summary, separate from planned signed evidence packs or point-in-time audit artifacts. A server event records release of the data. Browser file persistence cannot be inferred from that event. Treat downloaded reports as sensitive.

## Design system and maintenance

The shell uses React Router with lazy feature modules, TanStack Query for server state, TanStack Table for records, Recharts for trend visualization, Lucide icons and locally hosted Inter. The [theme stylesheet](../frontend/src/index.css) exposes Tailwind semantic tokens in light and dark themes. Use `page`, `panel` and `gutter` spacing with the `caption`, `body`, `section`, `page` and `kpi` text sizes. Pair severity colors with readable status text.

Reusable [UI components](../frontend/src/components/ui) cover shadcn-style buttons with variants, native fields and selects, Radix dialogs and drawers, tables, status badges, KPI and chart panels, loading skeletons, error and empty states and toast notifications. Shell-specific components live in [components/shell](../frontend/src/components/shell). Add a new permission to the backend allowlist and its tests before exposing a destination. Add the route, projection and decoding tests, then verify both permitted and denied users.

See [verification and open gates](verification-shell.md), [authentication](authentication-api.md) and the [permission matrix](../SECURITY.md#permission-matrix).
