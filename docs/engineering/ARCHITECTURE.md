# System architecture

The modular monolith serves one demonstration organization. The [current inventory](../release/inventory.md) covers 64 SQLAlchemy tables at migration 0017. Earlier design notes below describe individual milestones. See the [schema](DATABASE_SCHEMA.md), [dictionary](../../DATA_DICTIONARY.md) and [runtime verification limits](../verification-shell.md).

The [React shell](../application-shell.md) uses the same origin for API requests. A session store holds the access token in memory. The API returns canonical grants from its live role allowlist. One route registry drives protected navigation and search. TanStack Query keys separate accounts and datasets, and identity changes clear cached responses. The reporting router reuses ERM analytics and audit engagement scopes. It adds no tables or services.

dataset_generation_runs identifies a source snapshot. Each control run references one exact definition version; a future suite orchestrates multiple runs. Relationally valid but anomalous P2P records remain representable for controls. Ready source rows are guarded in SQL; derived findings remain mutable. Normalized role, evidence, document and model registry tables do not imply implemented authentication, control execution or AI services.

The generator now builds seeded P2P workflows, isolated evaluation labels and validated CSV/JSONL artifacts. Its CLI-only loader uses scoped table allowlists, Core batched inserts, SQL reconciliation and atomic ready publication. Explicitly confirmed synthetic reset uses owner credentials and migration 0004; ready guards remain active for runtime users. Files/labels do not enter API feature state. See [generator design](DATA_GENERATION.md) and [qualified execution results](../verification-generation.md); the [final audit](../release/FINAL_AUDIT_REPORT.md) covers later database checks and the remaining provider evaluation.

## Components and deployment

```mermaid
flowchart LR
    User[Analyst / Auditor / Viewer / Admin] --> UI[React TypeScript UI]
    UI -->|HTTPS /api/v1| API[FastAPI modular application]
    API --> Auth[Identity and authorization]
    API --> P2P[P2P data and lineage]
    API --> Risk[Controls KRIs findings reporting]
    API --> AI[Model inference and RAG orchestration]
    Auth --> DB[(PostgreSQL and pgvector)]
    P2P --> DB
    Risk --> DB
    AI --> DB
    API -->|persist jobs| DB
    Worker[Worker from same backend package] -->|claim jobs| DB
    Worker -->|same services| Risk
    Worker -->|same services| AI
    AI -->|minimized authorized context| Provider[Gemini OR OpenAI]
    Generator[Seeded data generator] -->|validated manifest and files| P2P
    Training[Offline ML pipeline] -->|approved model artifact| AI
    Training --> MLflow[MLflow experiment tracking]
```

Local Compose is configured for frontend, API, PostgreSQL/pgvector and a one-shot migration task. PostgreSQL uses a named volume and is published only on loopback for host development. A worker from the backend package runs control jobs. Training can record experiments in MLflow. No Redis, Kafka, separate vector service, or Kubernetes initially. Development uses a Vite API proxy; a future production deployment must serve UI/API behind TLS. PostgreSQL and MLflow are never browser APIs.

## Module responsibilities

| Module / planned location | Responsibility and owned state |
| --- | --- |
| frontend/src/features/ | Dashboard, P2P explorer, controls, findings, models, policy assistant, reports, administration; TanStack Query for server state, Table for filtered lists, Recharts for API aggregates |
| frontend/src/components/ | Accessible shadcn/ui components and shared states; Tailwind tokens; no alternative source of business calculations |
| backend/app/modules/identity/ | Users, four roles, sessions, permission checks; no open registration |
| backend/app/modules/p2p/ | Dataset ingestion, provenance, vendor/PO/receipt/invoice/approval/payment reads, validation and reconciliation |
| backend/app/modules/risk/ | Control definitions, executions, evidence, KRI calculations, deterministic risk categorization |
| backend/app/modules/findings/ | Findings, ownership, remediation, independent review and change history |
| backend/app/modules/intelligence/ | Approved model scoring, SHAP outputs, RAG request orchestration and persisted recommendation references |
| backend/app/modules/reporting/ | Scoped dashboards, evidence exports and report snapshots |
| backend/app/core/ and backend/app/jobs/ | Configuration, DB transactions, authentication dependencies, structured logging; durable job lifecycle |
| data_generation/ | Reproducible normal and injected exception scenarios, manifests and separately stored ground truth |
| ml/ | Feature definitions, offline splits, baselines, XGBoost, SHAP, MLflow tracking and model cards |
| rag/ | Document parsing/chunking, embedding/provider boundary, authorized retrieval, prompt versions and evaluations |
| tests/, reports/, docs/ | Verification suites, report templates/generated evidence, contracts and decision history |

Python packages for data generation, ML and RAG share the root uv.lock. The frontend is an npm workspace with one root package-lock.json. Train-time code does not run during API startup; backend intelligence uses only approved local artifacts and minimal inference dependencies. The API layer may call library code in rag/ and ml/; those libraries must not depend on FastAPI routes or frontend code.

## Business lifecycle and investigation

```mermaid
flowchart TD
    V[Vendor onboarding and approval] --> PO[Purchase order and authorization]
    PO --> GR[Goods receipt or return]
    GR --> I[Invoice and line matching]
    I --> A[Invoice approval history]
    A --> P[Recorded payment and allocation]
    P --> S[Validated immutable dataset snapshot]
    S --> C[Versioned deterministic controls]
    S --> M[Approved anomaly model]
    C --> E[Evidence and exceptions]
    M --> E
    E --> F[Analyst creates finding]
    F --> R[Owner submits remediation evidence]
    R --> Review[Independent auditor review]
    Review -->|accept| Closed[Closed with audit event]
    Review -->|reject| F
    Policy[Policy RAG with citations] -. recommendation .-> F
```

The P2P lifecycle is represented through imported historical events; this project does not operate an ERP or execute bank payments. Store events with effective timestamps, actors and source references so controls reconstruct conditions as of invoice/payment time. Source status and amounts are not overwritten to make exceptions disappear. Corrections create a new dataset version.

Datasets transition `draft -> validating -> ready` or `rejected`. Only ready immutable versions can drive runs. Controls produce `pass`, `fail`, `not_evaluated`, or `error`; missing evidence is never a pass. A failed or partial run cannot be presented as complete. Findings transition `open -> in_review -> closed`; rejection returns to open; auditor reopening requires a reason. Creator/remediation owner cannot approve their own closure, including an administrator.

## Database and consistency boundaries

One application schema with ownership by module; Alembic manages schema changes. [docs/data-model.md](../data-model.md) defines tables, constraints and relationships. All financial records and derived results carry dataset lineage. Canonical data references use dataset-qualified foreign keys; external references live only in staging until validated. A finding links preserved evidence and specific run versions rather than a mutable dashboard row.

Imports use staging, bounded batches and an atomic publish of a ready snapshot after validation. A failed batch cannot expose a partly published dataset. Control/scoring jobs read a fixed snapshot; unique execution keys prevent retry duplicates. Finding transitions use optimistic concurrency and insert their audit event in the same transaction. Dashboard/report queries pin dataset, run, as-of date, period and currency so drilldowns reconcile. Evidence is immutable; findings record later dispositions separately.

Jobs have queued/running/succeeded/failed states, leases, attempt limits and error codes. A worker claims queued or expired leased work with PostgreSQL locking, records progress, and commits idempotent result batches. Failed work can be retried by an authorized analyst; job execution rechecks current permissions and input versions. A queue broker is unnecessary until measured contention or deployment needs justify one.

## ML and RAG boundaries

ML trains offline using time-separated splits and a vendor-disjoint diagnostic. Known synthetic scenario labels are evaluation truth only. Fit preprocessing on training data, compare rule-only and Scikit-learn baselines with XGBoost, and store SHAP explanations against exact model/feature versions. MLflow tracks runs; database model versions record approval and artifact checksums. Never deserialize user-uploaded model artifacts. Uncalibrated anomaly scores must not be labeled probabilities or combined with control severity as an unexplained risk score.

RAG ingests approved policy versions with content checksums and role ACLs. Filter documents by current permissions before selecting vector neighbors; save cited chunk/version IDs with the answer. Provider and embedding model are explicit configuration; the vector dimension and embedding version must match the index. Switching embedding models creates a new index/version and re-embeds the corpus; it cannot silently mix vector spaces. Provider outages return unavailable status, and insufficient support returns abstention. Only minimized synthetic context leaves the server, and model output cannot invoke tools or change records.

## API, security and operations

OpenAPI/Pydantic define typed contracts under /api/v1; [docs/api-contract.md](../api-contract.md) specifies requests, jobs, pagination and errors. Authentication and current database roles are checked at API entry and again for scoped resources. [SECURITY.md](../../SECURITY.md) defines token storage, permissions, audit logging, threat boundaries, and release checks. No organization-level isolation is claimed; document ACLs and finding assignments remain enforceable within this single organization.

Separate liveness `/api/v1/health` from readiness `/api/v1/ready`. The implemented source creates a DB engine without startup connectivity requirements, allowing liveness while the DB is down; readiness checks the extension and schema as well as a connection. Operational JSON logs include safe request IDs/status/duration and omit raw exception text, payloads and URLs. Security audit persistence remains phase 2 work. Later phases track jobs/provider usage and restore linked artifacts. The GitHub Actions definition is present but unexecuted; see [development commands](../development.md) and [docs/testing-strategy.md](../testing-strategy.md).

## Implemented control slice

Twenty registry definitions and an operational-only Python/Decimal executor now sit in backend/app/modules/risk/controls. PostgreSQL queues individual versioned runs; the worker uses SKIP LOCKED and transactional publication, not HTTP background tasks. Content/scope fingerprints reuse unchanged results; exceptions remain distinct from human audit findings. Append-only reviews and dataset/department scope bound evidence access. API identity integration is deliberately denied by default pending JWT/session implementation. Migration 0005 adds one review table and two optional source/run fields (41 tables, 118 FKs). See [control execution](../controls.md), [matrix](../audit/RISK_CONTROL_MATRIX.md) and [measured verification](../verification-controls.md). KRIs, investigation UI, full identity and PostgreSQL runtime acceptance remain open.

## Invoice ingestion and data governance slice

```mermaid
flowchart LR
    Caller[Authorized analyst or admin] --> Bounded[Bounded raw CSV/XLSX upload]
    Bounded --> Parser[Safe text-only parser]
    Parser --> Upload[(Immutable bytes and staging rows)]
    Ready[(Ready P2P reference snapshot)] --> Validator[Versioned DQ rules]
    Upload --> Validator
    Validator --> Report[(Immutable validation report)]
    Report --> Auditor[Independent auditor disposition]
    Auditor --> Reviews[(Append-only review history)]
```

The governance module uses the same application/database/roles/audit boundary. Files are never extracted to disk or promoted automatically. At most 5 MiB / 10,000 rows are synchronously parsed/validated; no request-lifetime background job is used. Larger import processing is explicitly outside this bounded contract and must adopt the durable worker. Raw source bytes/rows remain isolated from operational control/ML inputs. Typed imports do not exist yet. Business HTTP now uses the identity/session/explicit route-policy boundary; live authenticated integration remains unverified. See [data governance contract](DATA_QUALITY.md).

## ML source and research boundary

```mermaid
flowchart LR
    Snapshot[Checksum-verified immutable synthetic snapshot] --> Replay[Strictly prior effective-event features]
    Truth[Private recipe labels] --> Offline[Offline chronological splits and evaluation]
    Replay --> Offline
    Offline --> Bundle[Versioned config preprocessing models metrics]
    Offline -. optional local .-> Tracking[MLflow file tracking]
    Bundle --> Registry[Operator registration and independent department approval]
    Registry --> Queue[PostgreSQL scoring jobs]
    Canonical[Scoped canonical invoice UUIDs] --> Queue
    Queue --> Worker[Same-package scoring worker]
    Replay --> Worker
    Worker --> Alerts[Scores and pending review recommendations]
    Alerts --> Review[Independent append-only auditor dispositions]
```

Only baseline/offline mechanics have executed. Candidate fitting/SHAP/MLflow, live authentication and SQL approval/queue/review integration remain acceptance gates. No new network service. ml/ imports pure control artifact-reading helpers, not HTTP routes. Backend owns ready snapshot selection, scope, approval and persistence. A global benchmark is research only under current department-only independent approval; --department yields matching train/serve context. Mutable scoring jobs are not tamper-proof evidence; source snapshots and append-only reviews retain their existing boundaries. See MODEL_CARD.md for simulated label maturity and incomplete real ingestion-time history.

## Enterprise risk source boundary

```mermaid
flowchart LR
    Policy[Immutable illustrative policy version] --> Profile[Department risk register]
    Profile --> Assessment[Append-only human assessment and score snapshot]
    Controls[Versioned controls] --> Profile
    Violations[Scoped control exceptions] --> Evidence[Preserved evidence links]
    Alerts[Scoped unconfirmed anomalies] --> Evidence
    Evidence --> Assessment
    Assessment --> Review[Independent review acceptance or closure]
    Profile --> Events[Versioned before-after history and audit]
    Review --> Events
    Events --> Analytics[As-of 25-cell heatmap and monthly trends]
    Assessment --> Analytics
```

risk/erm contains pure scoring/workflow/analytics and the owning SQL service/API. Reuses existing risk register, assessments, control mappings, identity, audit and scoped alert models; no new service. Existing financial sources and ML/control findings are unchanged. Policy/evidence/assessment histories are append-only in migration source; mutable register rows use expected versions and atomic audit/events. Histories preserve method/configuration context and do not backfill unknown legacy observations. Actual SQL/HTTP behavior remains unverified; see RISK_METHODOLOGY.md.

## Audit workflow source boundary

```mermaid
flowchart LR
    Controls[Department control violation] --> Draft[Human-authored audit draft]
    Manual[Assigned auditor judgment] --> Draft
    Engagement[Scope objectives dates and auditor assignments] --> Draft
    Owner[Control owner response] --> Review[Independent audit review]
    Draft --> Review
    Review --> Approved[Approved recommendation]
    Approved --> Task[Owner-assigned remediation tasks]
    Task --> Evidence[Original bounded evidence bytes and metadata]
    Evidence --> Validation[Independent task verification and fresh closure evidence]
    Validation --> Closed[Explicit human closure]
    Draft --> History[Append-only workflow events and audit]
    Task --> History
    Validation --> History
```

Existing five audit models are reused; only assignment/attachment/event tables are added. One engagement transaction/lock/version guards all nested writes. Original source controls/invoices never mutate; control-to-draft preserves detected facts while the auditor supplies judgment. Small attachments stay in PostgreSQL for atomic evidence/history publication. The pure detector-to-closure scenario ran; PostgreSQL/HTTP acceptance remains blocked. See AUDIT_WORKFLOW.md and docs/verification-audit-workflow.md.

## Authentication boundary (revision 0010)

The modular identity service now owns local credentials, session rotation/revocation, PostgreSQL login counters and explicit operator seeding; it remains in the existing API process. React holds access JWTs in memory, while an HttpOnly refresh cookie and a separate session-bound CSRF token support same-origin restoration. Principal verifies signature/claims and persisted session/user/current role before an explicit route policy and existing object-scope checks. Production docs are disabled; TLS terminates at an explicitly trusted proxy. Runtime acceptance remains open; see SECURITY.md.

```mermaid
sequenceDiagram
    participant UI as Same-origin React UI
    participant API as FastAPI identity/principal
    participant DB as PostgreSQL
    UI->>API: JSON login + exact Origin
    API->>DB: Atomic attempt counters
    API->>API: scrypt verification
    API->>DB: Session + refresh hash + audit transaction
    API-->>UI: Short JWT (memory) + HttpOnly refresh + CSRF cookie
    UI->>API: Protected request with Bearer
    API->>DB: Live session + current identity/role/department
    API->>API: Route policy + owning domain object authorization
    UI->>API: Refresh cookie + Origin + CSRF header
    API->>DB: Lock user/session/token; consume old hash; insert new hash
    API-->>UI: Rotated cookie + short JWT
    Note over API,DB: Spent-token replay commits family revocation before denial
```

## Compliance Copilot extension

Pure RAG boundaries live in rag/; identity/ACL/transaction/provider orchestration lives in the existing backend intelligence/copilot module. Original policy bytes/page extraction feed immutable page-local chunks, permanent offline vectors and optional separate semantic profiles. Authorization/metadata predicates and parent source locks precede retrieval; structured generation is gated by three explicit outbound approvals. Owner-private history checks current source grants before loading saved response text. The full sequence, provider contracts, API and residual risks are in COMPLIANCE_COPILOT.md. Offline source-derived excerpts and actual external generation remain distinct modes. Runtime/PostgreSQL/provider/PDF acceptance is not inferred from offline tests.

## Evaluation boundary

The offline benchmark in rag/benchmark.py and rag/evaluation.py loads sealed synthetic source/case versions, sends only runtime inputs through existing ACL/retrieval/response helpers and scores outcomes against independent annotations. It exports private local artifacts; it neither writes operational tables nor invokes providers. Optional generated-response imports require exact question/context hashes and separate run-bound human reviews. Evaluation fixtures never enter the application seed. See [RAG_EVALUATION.md](../evaluation/RAG_EVALUATION.md); authenticated PostgreSQL/vector and provider execution remain separate runtime gates.

## AI model governance boundary

The model_governance module supplements the existing intelligence registry with explicit per-version context, owner, policy and review history. It reuses evaluation/drift tables and independent anomaly review, exposes thirteen authenticated route contracts, and gates the existing artifact inference path. Root lock order is model_versions → model_governance; child issue/evidence changes and immutable events/audit share the transaction. Canonical source monitoring computes three bounded feature distributions locally; no new worker/service, model upload path or MLflow server is added. [AI_GOVERNANCE.md](../evaluation/AI_GOVERNANCE.md) documents lifecycle, framework mapping, source ER extension and unverified runtime boundaries.
