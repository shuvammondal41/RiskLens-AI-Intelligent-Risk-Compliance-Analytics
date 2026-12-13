# Requirements

All behavior in this document is required future behavior, not implemented functionality. `Must` requirements are phase acceptance gates. Targets in PROJECT_METRICS.md are not achieved results. Initial scope is one demonstration organization, synthetic data, and analytical investigation of historical P2P records.

Persistence source now exists for all requested domains; service-level requirements below remain acceptance targets. DATABASE_SCHEMA.md defines 40 tables and 116 FKs, distinguishes essential relational constraints from permitted synthetic business anomalies, and records unavailable runtime verification. Schema definitions do not satisfy authentication, generation, control, audit workflow or AI functionality requirements by themselves.

## Functional requirements

| ID | Requirement | Acceptance evidence / planned phase |
| --- | --- | --- |
| FR01 | Authenticate users with JWT access tokens, secure password hashing, revocable sessions and four roles: admin, analyst, auditor, viewer | Login/expiry/revocation tests and role-denial matrix; phase 2 |
| FR02 | Enforce permissions on every object, export, retrieval and asynchronous task; keep user administration separate from evidence approval | Direct API denial tests and independent closure checks; phases 2–3 |
| FR03 | Generate reproducible synthetic P2P data with 100,000 accepted posted invoice transactions, linked lifecycle records and separate scenario labels | SQL count, manifest hashes, referential integrity and repeatability evidence; phase 2 |
| FR04 | Validate typed imports and preserve source provenance, rejection reasons and immutable dataset versions | Invalid amounts, references, duplicate IDs, partial batch and replay tests; phase 2 |
| FR05 | Explore vendors, POs, receipts, invoices, approvals and payments with bounded pagination, allowlisted filters and source-linked drilldowns | API-to-database reconciliation and UI behavior tests; phase 3 |
| FR06 | Execute C01–C20 with explicit eligibility, parameters, evidence and pass/fail/not-evaluated/error outcomes | Catalog scenario tests and idempotent reruns; phase 3 |
| FR07 | Compute K01–K15 from persisted source/control results with explicit dates, currency, denominators and missing-data states | Hand-calculated fixtures and SQL reconciliation; phase 3 |
| FR08 | Provide a dashboard with actual filtered totals, trends, concentrations, control exceptions and drilldowns | Same-scope API/table/chart reconciliation; empty/loading/error states; phase 3 |
| FR09 | Create evidence-linked findings with severity, business impact, owner, recommendation, due date, response and independent closure | Valid and denied state transitions, concurrency, reopen audit trail; phase 3 |
| FR10 | Train and compare anomaly models using train-only preprocessing, frozen holdout and documented leakage protections | Reproducible baseline/XGBoost evaluation and SHAP examples; phase 4 |
| FR11 | Govern models with MLflow lineage, feature/schema checks, model cards, explicit auditor approval and rollback selection | Unapproved/incompatible artifact denied; approved version reproduced; phase 4 |
| FR12 | Ingest approved policy documents, retrieve permission-filtered chunks and answer using configurable Gemini or OpenAI | Citation support, ACL isolation, missing-key/outage/abstention tests; phase 5 |
| FR13 | Keep AI findings and report text labeled as drafts; require a user to adopt recommendations | No AI-driven writes or closure; human review event captured; phase 5 |
| FR14 | Evaluate RAG on 30 versioned questions, including answerable, unanswerable, access-denied and prompt-injection cases | Retained question set, expected sources, reviewer rubric and run evidence; phase 5 |
| FR15 | Generate scoped CSV evidence exports and Markdown client-facing audit reports containing methodology, exceptions, management responses and limitations | Export permissions, formula-injection tests, stable source references and snapshot totals; phase 6 |
| FR16 | Expose at least 25 meaningful business endpoints through versioned OpenAPI contracts | Route inventory plus authorized/denied contract tests; health/docs routes excluded; phase 6 |
| FR17 | Record append-only audit events for sensitive actions, including denied access, role changes, exports, review decisions and model approvals | Runtime role cannot alter history; sensitive write rolls back if audit insertion fails; phases 2–6 |
| FR18 | Run long operations as durable jobs with idempotency, bounded retries, visible status and safe recovery | Interrupted/replayed job tests without duplicate publication; phases 2–5 |

## Business semantics

- The 100,000-transaction target counts accepted posted invoice headers in one benchmark dataset, not invoice lines, payments, generated staging rows, or a sum of lifecycle records. Include normal and deliberately anomalous but structurally valid records. Reject malformed records into staging with reasons.
- Monetary values are Decimal/NUMERIC; totals reconcile at currency precision. Keep currencies separate in the initial dashboard. Cross-currency consolidation requires a later recorded FX source and snapshot decision.
- PO/invoice matching is line-level and aggregates valid receipts and returns up to the as-of date. Partial receipts and partial payments must not create duplicate exceptions. Tax/freight are separate fields; C05 compares net goods amounts and quantities. Document unsupported service/milestone scenarios as ineligible.
- Source events use UTC with explicit effective times and actors. Approval and vendor status controls use historical state, not the latest state alone. Date-only due dates and reporting boundaries have an explicit reporting timezone (UTC initially).
- Every run saves definition versions, eligibility, parameters, dataset, time window, as-of date, actor and completion status. Repeated execution with the same idempotency key returns the same job; a deliberately new run gets a new ID.
- Unavailable evidence yields `not_evaluated` with a reason; execution failures yield `error`. Completion and coverage are distinct: a successful run may still have ineligible records, which reports must disclose.
- Severity is a versioned example policy based on likelihood and impact, not a fabricated fraud probability. Control failures indicate exceptions, not confirmed fraud. Residual risk requires a documented human judgment and rationale.
- Four-role access and segregation rules follow SECURITY.md. Analysts propose remediation; auditors review independently. Administrator authority does not override self-review restrictions or grant unlogged modification of evidence.

## Nonfunctional requirements

| ID | Requirement | Acceptance method |
| --- | --- | --- |
| NF01 | Typed, maintainable modular monolith; no unnecessary service infrastructure | Boundary review, Python/TypeScript static checks, dependency direction checks |
| NF02 | Meaningful automated tests for all critical financial rules, access boundaries, finding transitions and provenance | PyTest/Vitest/Playwright evidence, at least 50 meaningful passing tests; counts alone insufficient |
| NF03 | No secrets in repository, UI bundle, logs or artifacts; least-privilege database accounts | Secret scan, build inspection, negative privilege tests |
| NF04 | Reproduce generation, control outputs and ML evaluation from versioned inputs | Manifest/checksum comparison, deterministic ordered outputs and tolerance-documented ML comparisons |
| NF05 | Accessible keyboard workflows, semantic tables, labeled controls, visible focus and non-color-only status; target WCAG 2.2 AA | Automated accessibility checks plus manual keyboard/screen-reader spot checks; no conformance claim without audit |
| NF06 | Responsive analytical UI with server pagination and aggregation; no loading 100k records into browser memory | Bounded-query tests and representative browser journey |
| NF07 | Proposed benchmark: p95 list/dashboard API response at most 1 second for 10 concurrent authenticated users on 100k invoices after warm-up | Measure at phase 6; report hardware, query mix, indexes, sample count and failures; excludes AI, jobs and exports. Target not an SLA or achieved result |
| NF08 | Proposed benchmark: full deterministic control suite within 5 minutes on the declared reference machine | Measure wall time, peak memory and coverage on fixed 100k dataset; tune SQL/vectorization based on profiling |
| NF09 | Bound external-provider calls, tokens, concurrency and retries; disclose cost and unavailability | Timeout/rate-limit tests; measured usage ledger; no invented zero-cost claims |
| NF10 | Auditability and recovery: atomic sensitive writes, immutable snapshots, checked model/report artifacts, tested restore | Failure injection, lease recovery and backup/restore rehearsal; no uptime/RPO/RTO claim until measured |
| NF11 | Reproducible CI and local runtime using pinned dependencies, migrations and documented environment inputs | Clean checkout build and isolated integration run; unimplemented in phase 0 |
| NF12 | Human-facing outputs include source scope, assumptions, limitations and review status | Report/template review and API contract checks |

## Out of scope and assumptions

No live ERP or bank integration, autonomous payment blocking, external sanctions service, full multi-tenancy, enterprise SSO, real client data, automated regulatory certification, or production availability commitment. Currency choices, business units, approval matrix, aging windows and tolerances are example policy inputs, not PwC policies. Initial document ingestion supports bounded plain text/Markdown; PDF/OCR and arbitrary websites need a later parser/security decision. Budget and provider retention terms must be reviewed before any non-synthetic context is allowed; that use is outside initial scope.

SOX/COSO-style terminology may inform original risk-control examples, but the portfolio must distinguish illustrative mappings from an assessment against authoritative licensed standards. Audit conclusions remain human-authored and evidence-limited.

## Data governance implementation contract (invoice staging slice)

DQ-G01: Authorized admin/analyst users submit bounded raw CSV/XLSX invoice headers against a ready reference snapshot; department users cannot ingest or read other scopes. DQ-G02: Retain exact original bytes/hash, source metadata, actor/ingestion timestamp, original parsed rows, decode/transformation history and immutable versioned validation outcomes. Malformed/unsafe files reject explicitly; never silently repair/delete business rows. DQ-G03: DQ-001–018 in DATA_QUALITY.md cover all eight quality dimensions; rule selection, currency allowlist, arithmetic tolerance and explicit as-of/age are configurable. DQ-G04: Count failed rule-row checks and distinct rejected rows separately; display per-dimension/equal-weight score, null/unavailable outcomes and coverage. DQ-G05: Expose bounded upload, validation/history/summary, rejected-record, exception, trend and lineage APIs; independent auditor append-only dispositions preserve evidence and scores. DQ-G06: Verify malicious formats, duplicates, dates/decimal amounts, references/relationships, scope/roles, scoring, migration/rollback and atomic publication on the real stack. Passing offline rules does not satisfy SQL/HTTP acceptance. No automatic canonical import, arbitrary entity mapping or frontend upload UI is part of this bounded slice.

## ML slice contract

- ML-G01: Seventeen allowlisted features at effective invoice arrival; strictly prior event/history joins, same-day grouping, USD cohorts, Decimal source arithmetic. Actual ERP availability and annotation history must precede any live claim.
- ML-G02: Fixed chronological boundaries, connected obligation/recipe purging, simulated 30-day label maturation and recorded outcome availability; train-only preprocessing. Label files never reach inference or features.
- ML-G03: Fixed amount/Isolation Forest/novelty LOF/weighted XGBoost comparison; validation-only F1 threshold, explicit unavailable metrics, confusion/FPR/AP/ROC and measured preprocessing/scoring latency. No automatic promotion or probability calibration claim.
- ML-G04: Versioned preprocessing/model/config/data/split/source/library hashes and evaluation artifacts; optional local MLflow records actual status. Exclusive-create outputs; never load client model files or accept feature/label vectors over HTTP.
- ML-G05: Approved checksum-pinned local model, ready canonical dataset, scoped IDs, current active identity and post-validation invoice dates required. Durable PostgreSQL job, bounded batch and rechecked execution rights.
- ML-G06: Independent auditor recommendations preserve scores, previous-review checks and audit events; no anomaly decision confirms fraud. Readiness head 0007 is required for new persistence.
- ML-G07: Candidate fitting/SHAP/inference repeatability, real database upgrade/rollback/worker/concurrency/RBAC and deployed latency remain acceptance gates. Offline baseline evidence is not substitute acceptance.

## Enterprise risk slice

- ERM01: Complete scoped register profile, root cause/owner/process/category/review date/mitigation/appetite; immutable source dataset/department; versioned policy definitions and control-version mappings.
- ERM02: Strict 1–5 ratings, documented max impact, Decimal inherent/residual formula, four-place effectiveness 0–1, configurable severity and inclusive appetite; currency-paired estimates remain distinct from risk index and actual loss.
- ERM03: Owner/admin create/edit/assess/escalate/mitigate/reopen; independent auditor review/accept/close with freshness/evidence/appetite guards and explicit rationale; stale versions conflict.
- ERM04: Immutable assessment and actor/time/before-after histories, atomic audit; append-only scoped note/control/anomaly/audit links without changing source observations or confirming fraud.
- ERM05: Risk/policy/category/score/heatmap/trend APIs with bounded deterministic pagination/history and as-of timestamps; all 25 inherent cells; unknown/stale/legacy and mixed-policy means explicit.
- ERM06: Preserve legacy register/assessment fields and avoid synthetic historical backfills. Verify new schema, Decimal, grants/rollback and workflow/scope/concurrency on PostgreSQL before runtime acceptance. Pure-domain tests are not HTTP/database evidence.
- ERM07: Methodology is original and illustrative, inspired by public ISO/COSO principles; never label it official PwC scoring, a validated loss model or certified framework compliance.

## Audit workflow slice

- AUD01: Department/ready-dataset engagement scope/objectives/processes/dates, active lead/assigned auditors and controlled engagement status transitions.
- AUD02: Manual or source-violation draft finding with complete human report fields, explicit Decimal estimate/unknown basis, immutable response/evidence linkage and review before approval.
- AUD03: Six ordered finding stages; current assigned-auditor creation, independent approval/verification/closure, owner/assignee remediation, contributor exclusions after role changes and no client identity bypass.
- AUD04: Bounded original evidence attachment bytes, SHA-256, uploader/time/purpose/parser metadata, strict file trust boundary, scoped inert download and explicit no-malware-scan/unsupported-format limits.
- AUD05: Responsible-owner tasks/deadlines/progress notes, overdue indicator, original completion evidence, independent task verification and fresh reviewer-uploaded closure proof. No auto-completion/closure.
- AUD06: Expected engagement versions, atomic state/event/audit writes, immutable application histories, paginated APIs and conservative legacy/downgrade preservation.
- AUD07: Reproducible synthetic detector-to-domain-closure sample plus meaningful workflow/authorization/file tests. Real PostgreSQL/HTTP verification remains a separate acceptance gate; do not substitute simulated actors for authenticated users.

## Authentication acceptance clarification — 2026-12-13

Four display roles map to existing admin/analyst/auditor/viewer codes; Executive Viewer is limited to authorized aggregate reports and own identity. The implementation uses the user-permitted documented scrypt alternative, short-lived validated JWTs, server-checked revocable sessions, strict rotating hashed refresh tokens, Origin/session-bound CSRF, PostgreSQL login limits and administrator lifecycle management. No browser-persistent authentication token, startup/default demo credential or new infrastructure service. All new business routes must declare an explicit policy; domains retain object-scope/independent-review checks. Production must reject demo accounts/insecure settings and require HTTPS. Offline/frontend checks are evidenced separately from unexecuted SQL/HTTP/concurrency/deployment acceptance in docs/verification-security.md.

## Compliance Copilot acceptance clarification — 2026-12-14

Source now supports bounded PDF/TXT ingestion, versioned page/section chunks, local/offline and provider semantic embeddings, pre-ranking document ACL/department/metadata filters, structured cited advisory tasks and owner-private revocation-safe history. Only original synthetic demonstration policies are provided. Missing keys/default settings preserve a clearly labelled lexical retrieval-only mode; they never pretend to call a provider. Condition evidence is required before drafting a gap/finding conclusion. Current verification and open live PDF/SQL/HTTP/provider/type/scan gates are in docs/verification-copilot.md; source capability does not close those acceptance requirements.

## AI governance acceptance clarification — 2026-12-14

AIG01: Version-level inventory/owner/intended use/context/limitations, original cards, artifact/dataset/evaluation lineage and optional existing MLflow run references. AIG02: Experimental → Under Review → Approved, with independent return/deprecation/retirement/resubmission, historical contributor exclusions, expected revisions and transactional immutable history. AIG03: Canonical department-scoped reference-only PSI/missingness with bounded explicit windows and insufficient-data handling; distinguish distribution drift from unmeasured performance degradation. AIG04: Owned AI risks/incidents, mitigation/evidence, independent closure/acceptance, overdue reviews and inference suspension. AIG05: Existing independent human anomaly-alert review; no automatic fraud confirmation or model promotion. AIG06: Original model card template, reproducible shifted-feature demo, domain/API/migration test sources and documented NIST-inspired, non-certified scope. Actual available verification and remaining SQL/HTTP/type gates: docs/verification-ai-governance.md.
