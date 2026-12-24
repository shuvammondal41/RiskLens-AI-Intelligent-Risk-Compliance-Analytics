# Planned API contract

The inventory combines planned routes and implemented contracts. Use the linked module contracts and FastAPI OpenAPI schema for each implemented path. The base path is /api/v1. Public health and readiness are separate from authentication. Protected routes enforce current role and object scope. See [SECURITY.md](../SECURITY.md).

## Conventions

- JSON uses snake_case, UUID identifiers, UTC ISO-8601 timestamps and ISO dates. Decimal money/quantity values are strings with explicit currency; risk scores are separately typed finite numbers. Reject unknown writable fields and invalid enum values.
- Lists return `{items, total, limit, offset}` with default limit 50 and maximum 200; use allowlisted filters/order_by plus a stable ID tiebreaker. All financial/derived queries require dataset_id and applicable period/currency/run_id; reject mixed incompatible scopes. Never silently choose a different run for a drilldown.
- Success uses 200 for reads/updates, 201 for created records, 202 plus job_id/status_url for queued work, 204 for logout. Errors use `{error: {code, message, request_id, details}}`; details are safe field errors, not SQL/stack traces. Use 401 for invalid identity, 403 for denied capabilities, 404 for absent or non-disclosable resources, 409 for conflicts/state/idempotency mismatch, 413 for size limits, 422 for validation, 429 for throttling, 503 for unavailable services.
- State-changing job creation requires an Idempotency-Key scoped to actor + route + input hash. Replay returns the same job/resource; changed payload with the same key is 409. Keep keys for at least the job and result retention period. Do not retry arbitrary non-idempotent writes automatically in the UI.
- Finding/model approval updates require the version observed by the client; stale updates return 409. Requests cannot supply actor identity, role grants outside admin schemas, review outcome on behalf of another actor, arbitrary artifact paths, SQL or external fetch URLs.
- Generate a request ID and propagate through jobs, evidence and audit metadata. Login, expensive job and AI routes have bounded body sizes, rate limits, token/cost budgets and timeouts. Actual thresholds are pinned and tested during implementation.
- CSV imports use bounded multipart uploads with a manifest and schema version. Reports export neutralized CSV or Markdown files through an authenticated download endpoint; no arbitrary local paths or public storage URLs.

## Session endpoints (not needed to pad the business target)

| Method and path | Behavior |
| --- | --- |
| POST /auth/login | Validate credentials, issue access token and refresh cookie |
| POST /auth/refresh | Rotate refresh token, CSRF validation, reuse detection |
| POST /auth/logout | Revoke current session and clear cookie |
| GET /auth/me | Return current user/role and allowed capabilities |

The [identity response contract](authentication-api.md) documents the exact grant format used by the browser. The [application shell API table](application-shell.md#data-contract-and-interpretation) describes six protected reads implemented alongside the existing domain routes. Its list projections return arrays with bounded limit and offset. The browser requests one extra row to detect the next page. Its monthly trend download uses an audited aggregate JSON response and client-side CSV formatting. The larger report artifact workflow below remains planned.

## Business endpoint inventory

The planned inventory below does not grant access. Executive Viewers can read only permitted aggregate summaries and their own identity. All exports require explicit permissions.

| Method and path | Purpose | Permission |
| --- | --- | --- |
| GET /users | List active/inactive users | Admin |
| POST /users | Provision a user without default password | Admin |
| PATCH /users/{user_id} | Change role/active state and revoke sessions | Admin |
| GET /datasets | List ready/authorized dataset versions | Read; non-ready imports visible only to Admin/Analyst |
| POST /datasets/generate | Queue seeded generation with validated manifest configuration | Admin/Analyst |
| POST /datasets/import | Queue validation/import of bounded source files | Admin/Analyst |
| GET /datasets/{dataset_id} | Manifest, lineage, validation summary and state | Scoped read |
| GET /vendors | Filter vendors by authorized dataset | Read |
| GET /vendors/{vendor_id} | Vendor lifecycle, bank-change evidence with safe tokens | Read |
| GET /purchase-orders | Filter POs and approval state | Read |
| GET /goods-receipts | Filter receipt/return lines | Read |
| GET /invoices | Paginated posted invoices | Read |
| GET /invoices/{invoice_id} | Invoice, PO/receipt matching and payment history | Read |
| GET /approvals | Filter approval events and authority evidence | Read |
| GET /payments | Recorded payment/allocation explorer | Read |
| GET /controls | List versioned definitions and parameters | Read |
| POST /control-runs | Queue versioned deterministic controls on ready snapshot | Admin/Analyst |
| GET /control-runs/{run_id} | Status, coverage and source/definition versions | Read |
| GET /control-results | Paginated evidence with outcome/control/entity filters | Read |
| GET /kris | KRI snapshots with numerator/denominator/coverage | Read |
| GET /dashboard | Scoped computed totals, trends and drilldown parameters | Read |
| POST /findings | Create evidence-linked draft investigation | Analyst |
| GET /findings | Filter investigations by scope/status/owner | Read |
| GET /findings/{finding_id} | Evidence, management response and review history | Read |
| PATCH /findings/{finding_id} | Update assigned finding, submit for review or add remediation | Assigned Analyst; version required |
| POST /findings/{finding_id}/review | Accept/reject/reopen with reason and independent actor | Auditor; version required |
| GET /models | List versions, model cards and approval status | Read |
| POST /models | Register artifact metadata from trusted offline training, no uploaded executable models | Analyst |
| POST /models/{model_id}/approval | Approve or revoke version with recorded rationale | Independent Auditor |
| POST /score-runs | Queue approved model inference | Admin/Analyst |
| GET /scores | Retrieve scores/SHAP with model/feature provenance | Read |
| POST /documents | Ingest bounded approved text/Markdown, provenance and role ACL | Admin |
| GET /documents | List only authorized published document versions | Scoped read |
| POST /rag/answers | Generate evidence-cited recommendation or abstention | Scoped read; rate limited |
| GET /rag/answers/{answer_id} | Retrieve own saved answer; recheck cited-document ACLs | Requesting user; redact/deny revoked context |
| POST /reports | Queue snapshot of audit report or evidence export | Admin/Analyst/Auditor |
| GET /reports/{report_id} | Report metadata, status and provenance | Authorized export role and object scope |
| GET /reports/{report_id}/download | Download scoped artifact, audit the access | Authorized export role and object scope |
| GET /jobs/{job_id} | Read progress/failure/result reference | Initiator; Admin/Auditor may inspect safe status |
| GET /audit-events | Filter security and review history | Admin/Auditor |

Liveness `/api/v1/health`, readiness `/api/v1/ready`, framework documentation and OPTIONS are operational routes outside the business endpoint target. These user-requested paths supersede the phase 0 /health/live and /health/ready proposal (ADR-015). Do not expose secrets, connection strings, stack traces or detailed infrastructure topology in public health responses.

## Response semantics for derived intelligence

A control result includes control_id/version, run_id, dataset_id, entity_type/id, outcome, reason, severity, evidence and parameters. A KRI includes definition version, value/status, unit, currency, numerator/denominator where applicable, scope and coverage. An ML score includes model/feature versions, score semantics, explanation and limitations. A RAG answer includes status (`answered`, `abstained`, `unavailable`), draft label, citations with immutable document/chunk IDs, provider/model/prompt versions and human-review requirement. An unavailable result never uses invented fallback values.

## Implemented control route contracts

Workspace transaction reads now accept `dataset_id` with bounded `limit`/`offset`, optional `search` (invoice number or vendor name), and optional invoice `status`. `GET /api/v1/transactions/{invoice_id}?dataset_id=…` returns only a scoped invoice with its purchase order, approvals, payment allocations and invoice-linked control flags; an inaccessible ID returns 404. `GET /api/v1/risks` also accepts bounded `search` on code/title alongside status and pagination. Authorized document source metadata includes current role grants; changing those grants still requires the administrator-only access route.

The current RC-001–RC-020 registry and eleven control method/path pairs are documented in [control execution](controls.md). They supersede planned control paths in the inventory above for this implementation slice. Source presence is not an accepted endpoint metric: identity integration, real OpenAPI/API and PostgreSQL acceptance are still blocked. All business routes deny access until trusted identity is supplied; no caller-controlled role/identity header is accepted.

Data quality source routes: [DATA_QUALITY.md](engineering/DATA_QUALITY.md) specifies eleven `/api/v1/data-quality` method/path pairs for raw uploads, configurable validation, summaries, rejected rows, exceptions, history, trends, lineage and independent review. They require the existing trusted identity boundary and do not yet count as accepted live business endpoints. CSV/XLSX bodies are raw binary with bounded size, not multipart; all reference facts come from the authorized ready database snapshot.

ML source adds seven scoped method/path pairs, documented in [ML API contract](ml-development.md). They remain deny-by-default with unverified SQL/HTTP acceptance; do not count the source inventory as verified business endpoints.

Enterprise risk adds 19 protected method/path source definitions documented in [ERM API contract](enterprise-risk.md), with explicit scoring/configuration/history/heatmap/trend behavior. They are not counted as verified business endpoints until HTTP authorization and real database acceptance pass.

Internal audit adds 20 source method/path definitions: [audit API contract](audit-api.md), [workflow](audit/AUDIT_WORKFLOW.md). Real HTTP/SQL authorization/closure acceptance remains open; source counts do not satisfy verified business-endpoint targets.

### Client reporting downloads

- `GET /api/v1/reports/exports/{kind}.{format}?dataset_id=<UUID>&offset=<0..10000000>`: bearer roles admin/analyst/auditor; `kind` is one of `transactions`, `control_results`, `control_violations`, `risks`, `audit_findings`, `remediation_actions`, `model_evaluations`, `data_quality`; `format` is `csv` or `xlsx`. Returns a scoped, allowlisted, spreadsheet-safe file with up to 10,000 rows and `X-Rows-Returned`/`X-Next-Offset` headers. Dataset must be ready. Unavailable kind/format/scope returns 404. See `REPORTING_GUIDE.md`.
- `GET /api/v1/reports/audits/{engagement_id}.pdf`: bearer roles admin/analyst/auditor, further restricted by engagement scope and auditor assignment. Produces a current-record audit report with separate currency totals and evidence references. Does not issue a frozen signed audit opinion.

### Implemented reporting extensions, December 2026

- `GET /api/v1/transactions?dataset_id=…&envelope=true` returns `{items,total,limit,offset}`. Count and page share department, readiness, literal invoice/vendor search and status filters. Ordering is invoice date descending and UUID ascending. Default 50, maximum 100. Omit envelope for legacy array consumers.
- `GET /api/v1/reports/indicators` returns scoped K01–K15 results with denominators, exclusions and currency under [policy KRI-1](../KPI_DICTIONARY.md).
- `POST /api/v1/reports` requires an Idempotency-Key of 8–128 alphanumeric, dot, underscore or dash characters. Supply dataset_id plus kind `audit` and engagement_id for Markdown, or an existing extract kind and optional offset for CSV. Returns 202 with job_id and status_url. Reuse the exact key and request to recover an interrupted queued task. Changed input returns 409.
- `GET /api/v1/reports/{report_id}` returns owner-scoped job status, origin request, scope, timestamps and SHA-256. `GET /api/v1/reports/{report_id}/download` rechecks current authorization and source equivalence and audits the outcome. Unauthorized object is hidden. Stale or incomplete artifacts return 409. All four report routes above require admin, analyst or auditor and object authorization.
