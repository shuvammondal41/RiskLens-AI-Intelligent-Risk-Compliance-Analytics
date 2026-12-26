# Phased implementation roadmap

**20 December 2026 IST. Phase 6 is in review. Acceptance is withheld.** See the [final audit](../release/FINAL_AUDIT_REPORT.md) and [evidence ledger](../../PROJECT_METRICS.md) for the current results. The earlier phase rows and dated implementation notes preserve the status recorded when each slice was first reviewed, beginning 13 December. Later verification supersedes the installation and test counts in those notes. Advance sequentially through dependencies; do not equate a file or route stub with an accepted capability. Each phase updates this plan, DECISIONS.md, relevant contracts, and the evidence ledger.

| Phase | Status | Scope and acceptance criteria |
| --- | --- | --- |
| 0 — Foundation | Complete for documentation scope | Inspect workspace and tools; preserve sibling projects; create eight foundational documents and modular directory placeholders; specify business workflows, 20 control designs, 15 KRI definitions, roles, API inventory, data boundaries, security, and test strategy. Verify local links and catalog inventories. Runtime behavior remains unverified. |
| 1 — Reproducible development stack | In progress; runtime acceptance blocked | Source scaffold implemented: FastAPI factory/lifecycle/settings/logging/errors/CORS/sessions, requested health/ready routes, Alembic baseline, React/Router/Query/API/status page, Tailwind/shadcn, Dockerfiles, Compose/pgvector/volume/health checks, safe environment setup, initial tests and CI definition. Frontend locked install/build/lint and 6 tests passed; Python lint/syntax and environment-generator self-check passed. Backend installs/uv.lock/tests/type checks/startup/migrations blocked by PyPI DNS failures; Docker/psql absent, so DB/connectivity/Swagger/Compose builds and persistence unverified. Node 24 container compatibility and scientific wheels remain unverified. Do not close phase until clean backend/image builds, migration upgrade/rollback, real API/UI/DB checks and CI/secret scans pass. Evidence: docs/verification-phase-1.md. |
| 2 — Identity, data and lineage | Schema/generator slices implemented; acceptance partly blocked | Historical schema: 55 tables / 158 FKs / 171 indexes through 0010 (original baseline: 40 / 116 / 127). Generator: seeded P2P workflows, 16 injection recipes, isolated labels, CSV/JSONL CLI, batch loader and owner-scoped confirmed reset migration 0004. Controlled-name benchmark generated/validated/exported 100,000 invoice headers and 1,125,724 operational rows; 27 core tests passed, real Faker and ordinary opt-in scale tests skipped (scale executed separately). NumPy/Pandas are real; names are explicitly stubbed in tests only. Remaining: install Faker/backend dependencies, apply/rollback/re-upgrade clean PostgreSQL, run load/count/reset/privilege and integrity tests, verify accepted invoice counts with SQL, verify implemented authentication/session/RBAC against real SQL/HTTP and implement canonical typed import promotion. The bounded invoice CSV/XLSX staging/18-rule governance slice now has offline evidence; its SQL/API acceptance remains open. Phase 1 runtime gates remain open. See docs/verification-generation.md and docs/verification-database.md. |
| 3 — Controls, KRIs and investigations | Control source/offline evaluation implemented; acceptance partly blocked | RC-001–RC-020 now have registry metadata, Python/Decimal rules, queue/worker persistence source, scoped APIs, append-only reviews and source migration 0005. Offline control/generator/source/env checks passed; retained 100k recipe-reference evaluation reports real FPs/FNs and unscored coverage. ERM now extends the register with versioned policies, Decimal assessment histories, independent review/acceptance/closure, signal/evidence links and bounded heatmap/trend source. Pure ERM tests passed; see RISK_METHODOLOGY.md and docs/verification-enterprise-risk.md. PostgreSQL migration/queue/worker/permissions/concurrency, authenticated API and strict type-check gates remain blocked; identity/session/route permission source is now implemented; authenticated SQL/HTTP acceptance remains open. Implement K01–K15 against immutable snapshots. Every control has positive, negative, and boundary fixtures; every KRI has reconciled numerator/denominator fixtures, including no-data states. Durable runs recover from interruption without duplicate results. UI tables and charts obtain data exclusively from scoped APIs. Findings require evidence, independent review, and auditable transitions. Dashboard totals reconcile to SQL on the same dataset, currency, period, and run. |
| 4 — ML and model governance | Source and baseline research implemented; acceptance partly blocked | Implemented seventeen effective-time features, chronological/group purging, simulated label maturation, train-only preprocessing, amount baseline, candidate/SHAP source paths, checksum bundles, scoped queue/reviews and 0007 source. Baseline executed on 100k source invoices; eligible train/validation/test 53,530/9,982/10,221, held-out precision .122967/recall .348703/F1 .181818. Isolation Forest/novelty LOF/XGBoost/SHAP/MLflow execution remains blocked by package access, not accepted as working models. Available selected suite 252 passed/4 skipped. See ML_MODEL_EVALUATION.md and MODEL_CARD.md. Remaining: resolve scientific lock/pins, fit all candidates and verify SHAP/reproducibility, run migration/worker/authorization tests and register independently reviewed department bundles. Log dataset hash, split manifest, configuration, metrics, and artifacts in MLflow. Evaluate on frozen holdout; report imbalance, precision/recall, PR-AUC, precision at analyst capacity, calibration if probabilities are claimed, and error slices. Do not promise uplift. Authorized inference returns model/version and limitations; no model receives automatic production promotion. |
| 5 — RAG and AI-assisted documentation | Source/offline slice implemented; runtime acceptance open | Ingest original/public policy documents with provenance and ACLs; use pgvector retrieval and configurable Gemini/OpenAI adapter. Answers cite accessible chunks or abstain; summaries remain drafts. Retain a reviewed 30-question evaluation set (18 answerable, 6 unanswerable, 6 adversarial) and reproducible run evidence, plus provider-outage and access-isolation tests. All must-deny access cases must pass; inspect citation support and abstention errors before enabling the feature. Absence of a key disables AI cleanly. |
| 6 — Integrated assurance and portfolio release | In progress, acceptance withheld | Deliver at least 25 meaningful authorized business endpoints from docs/api-contract.md, all four roles, and at least 50 passing meaningful tests with retained CI artifacts. Complete Playwright journeys and API-to-SQL reconciliations; benchmark representative 100k-invoice workload, publish measured results, resolve release-blocking security failures, and demonstrate restore. Produce risk-control matrix, audit report with management responses, model card, data dictionary, governance memo, and evidence-backed demo guide. Publish only claims verified in PROJECT_METRICS.md. |

## Definition of done per phase

- Required acceptance behavior works on a reproducible environment and has retained evidence (commit, command, environment, dataset/version, result, artifact reference).
- Critical business rules and abuse cases have meaningful automated checks. Failed or skipped checks are reported plainly; stubs, screenshots, and mock-only tests do not prove backend behavior.
- Security review covers changed trust boundaries. Runtime secrets and generated records are absent from tracked files. Documentation reflects the implemented scope.
- Migrations and data changes have a recovery path. No destructive reset, real ERP integration, live payment execution, or external publication is implied by this plan.
- Metrics remain `Not measured` until evidence exists; failed acceptance blocks the relevant phase rather than lowering the declared target silently.

## Scope and delivery risks

Local Docker/psql are absent and the installed Python/Node versions have not been checked against the requested stack. Phase 1 must resolve compatibility before adding features. Provider access, embedding cost/latency, model usefulness on synthetic labels, and control thresholds remain assumptions to validate. Human reviewers define the example policy and expected outcomes; the demonstration cannot claim general fraud detection or regulatory compliance.

Python 3.12.13 was found and a project environment created during phase 1; backend packages could not be installed; cached numeric/PyTest packages later enabled the qualified generator checks. The frontend passed on installed Node 26.0.0, while the pinned Node 24.14.0 Docker runtime remains untested. Frontend success does not resolve backend/container acceptance gates.

## Change log

| Date | Phase | Change | Evidence |
| --- | --- | --- | --- |
| 2026-12-10 | 0 | Created foundation and project layout; application implementation deferred | Eight root documents, five supporting contracts and 25 directory placeholders; in-session checks passed for local links, catalogs, API uniqueness and requirement inventories. Environment and verification results recorded in docs/environment.md. |
| 2026-12-10 | 1 | Implemented development scaffold and initial checks; acceptance remains open | Frontend build/lint/6 tests passed; backend execution and Compose blocked. Commands and exact limits in docs/development.md and docs/verification-phase-1.md; ADR-013–016 record current decisions. |
| 2026-12-10 | 2, schema slice | Implemented all requested domain models, frozen schema/role seed and database tests; no runtime acceptance | Source-verified 40 tables/116 FK relationships; schema, dictionary and full ER files added. Actual commands/blockers in docs/verification-database.md. ADR-017–021 record normalization and anomaly-preservation decisions. |
| 2026-12-10 | 2, generator slice | Implemented reproducible workflows, labels, CLI, batch loading and guarded reset; full-provider/DB acceptance remains open | 27 core tests passed / 2 skipped; separate controlled-name 100k CSV benchmark passed. Generation 7.503705667 s, validation 6.814416750 s, export 9.194818083 s. SQL counts/load time not measured. ADR-022–025 and docs/verification-generation.md retain context. |
| 2026-12-10 | 3, automated-control slice | Implemented all twenty RC controls, durable fingerprinted queue/worker source, scope/evidence/review APIs and migration 0005; no PostgreSQL/API acceptance claim | 133 available Python checks passed / 2 skipped. Offline twenty-control evaluation on the unchanged retained 100k dataset; per-control precision/recall/FP/FN and duration in docs/verification-controls.md. Four controls lack positive recipe references. ADR-026–029. KRIs, UI, identity and real SQL verification remain open. |
| 2026-12-10 | 2, data quality/governance slice | Added bounded CSV/XLSX invoice staging, 18 configurable rules/eight dimensions, immutable reports, independent reviews and 0006 source; no canonical promotion | 225 available checks passed / 3 skipped; separate 10k scale case passed. Actual counts/durations, sample workflow and blocked API/PostgreSQL/type gates in docs/verification-data-quality.md. ADR-030–032. |
| 2026-12-10 | 4, partial ML slice | Added chronological financial feature/training/inference source, immutable local bundles, optional tracking, bounded PostgreSQL scoring jobs/reviews and operator registry approval; default deny persists | 252 available tests passed/4 skipped. Baseline measured on 10,221 mature held-out invoices; ML candidates/SHAP/MLflow remain Not measured. Training exit 2 explicitly records blockers. Source inventory 46/132/143 through 0007; no PostgreSQL acceptance. ADR-033–036; ML_MODEL_EVALUATION.md. |

Phase 4 remains open. A source implementation and synthetic baseline do not satisfy candidate comparison, deployed inference, authentication, real database, drift, calibration or promotion acceptance. Earlier phase runtime gates remain open. The selected ML pin set is declared but unresolved; cached baseline NumPy differs and is reported honestly.

## Enterprise risk slice — 2026-12-13

Implemented original illustrative 1–5 likelihood/impact policy versions, residual scoring, complete register context, control/evidence links, stale-assessment handling, independent workflow decisions and before/after history. 0008 preserves legacy records without inventing context or past scores. Current source inventory 49/145/157 tables/FKs/indexes. 109 ERM cases passed within the selected 361-pass/4-skip suite (0.88 s); results are recorded in docs/verification-enterprise-risk.md and PROJECT_METRICS.md. ADR-037–040.

Acceptance remains open for actual migration/mapper/Decimal/grants, authenticated HTTP, owner/scope/evidence SQL, concurrency/atomic-audit behavior, mypy and container runtime. No frontend ERM screen, official PwC methodology, ISO/COSO conformity, calibrated loss estimate or implemented KRI is claimed. No earlier blocked phase is marked complete.

## Internal audit workflow slice — 2026-12-13

Implemented auditor-authored engagements/findings, six-stage finding lifecycle, owned remediation/progress, independent verification/fresh-evidence closure, transactional attachments and append-only application history. Migration 0009 preserves legacy observations and refuses destructive downgrade once new workflow data exists. A seeded original sample executes RC-001/RC-003 and the shared six-stage domain/file guards; it does not write a database or authenticate actors. 74 audit cases passed within the selected 435-pass/4-skip regression run (1.10 s); actual sample counts/source inventory and runtime limits are in docs/verification-audit-workflow.md and PROJECT_METRICS.md. ADR-041–044.

Remaining acceptance: install backend packages, run real PostgreSQL migration/mapper/grants/rollback checks and the SQL-loaded detector→persisted violation→finding→remediation→closure test; verify authenticated HTTP, stale writes, role revocation, audit-failure atomicity, file boundaries/integrity, and concurrency. No frontend screen, malware scanner, PDF/Office support, closed-finding reopening or postapproval amendment process is claimed. Earlier phase and authentication gates remain open.

## Authentication/security slice — 2026-12-13

Status: implemented source and offline crypto/policy/frontend verification; **runtime acceptance open**. Added four-role permission matrix and explicit route allowlist, five-minute JWTs, scrypt fallback hashing, PostgreSQL-backed revocable sessions/one-use refresh rotation/replay handling, login/logout/CSRF/rate limits, administrator account management and activation, production configuration/transport guards, safe security headers/log metadata, memory-only browser client and account page, explicit operator bootstrap/demo seed, and revision 0010. Existing ownership/department/independent-review restrictions remain; viewers are limited to scoped aggregate risk heatmap/trends and own identity. No new infrastructure service.

Actual broader available verification: 583 Python tests passed / four skipped (2.16 s); 11 frontend tests passed; production frontend build and lint passed. Source inventory is 55/158/171 tables/FKs/indexes, not applied schema. Backend security suite failed to load FastAPI; mypy absent; dependency install failed; Docker/psql absent. See docs/verification-security.md and PROJECT_METRICS.md for evidence/context. No account seed or live token flow was executed.

Acceptance still required: clean locked backend/container install; disposable clean upgrade/rollback/reupgrade/mapper parity; real login, current-role/object-scope denials, refresh rotation/reuse/logout/deactivation and concurrent rate limits; admin/last-admin races and rollback on failed audit; original API regressions with signed live sessions; TLS/proxy/cookies and frontend browser E2E; secret/dependency scans and deployment review. Do not mark identity or overall platform production-ready from offline checks. Recommended next phase is restore the backend/PostgreSQL development runtime and execute these gates before adding RAG or dashboard breadth.

## Backend static-check maintenance — 2026-12-13

User-reported CI gate: 79 mypy errors / 19 files; missing DB_PASSWORD during cleanup is secondary. Implemented explicit nullable snapshot guards, typed control containers, separated branch-local variables, typed governance counters, identity return/nullable guards, enum assignments and risk-analytics narrowing. Control definitions advance to version 2 under the existing immutable source-hash contract; historical reports remain unchanged. Cleanup now depends on successful credential setup. Migration 0010 has formatting-only changes with identical AST/SQL values; no DDL change.

Available regression checks: **589 passed / four skipped (2.04 s)**, plus passing Ruff lint, 132-file format, syntax and whitespace checks. Strict mypy remains enabled and **acceptance remains open**: local mypy/FastAPI unavailable, install failed DNS, and the full reported error block could not be retrieved. No claim that all 79 errors are fixed or CI is green. Details: docs/verification-type-safety.md. Next action is obtain full diagnostics/run strict mypy in the complete backend environment and finish remaining reported files.

## Compliance Copilot slice — 2026-12-14

Implemented original policy collection, bounded PDF/TXT ingestion source, immutable page/chunk/hash lineage, local lexical vectors, separate provider embedding profiles, pre-ranking document/department ACLs, exact pgvector retrieval source, metadata filters, consent/secret/injection boundaries, Gemini/OpenAI structured adapters, validated citations/uncertainty/abstention, owner-private revocation-safe history, nine authenticated API routes and the `/copilot` screen. Migration 0011 adds four tables and six FKs: current source 59/164/178 tables/FKs/indexes. No new service or provider key/default paid model.

Actual checks: 55 focused RAG cases passed / one PDF skip; available regression suite 653 passed / five skipped (2.83 s); 14 frontend cases, build/lint, Python lint/format/syntax/source checks passed. Offline demonstration loaded 10 original policies into 20 memory chunks with zero external calls. Thirty curated lexical evaluation questions found expected sources in 26/27 supported cases and handled all three unsupported/attack cases; no semantic/generation accuracy claim. Actual retained results and initial failed relevance/collection cases are in docs/verification-copilot.md and PROJECT_METRICS.md.

Acceptance remains open: install/lock dependencies, execute real PDF extraction, apply/rollback/reupgrade 0011 and mapper/grant checks, authenticated role/owner/source/history HTTP, vector/profile/filter/citation integrity, ACL concurrency and audit rollback, actual provider contracts and independently judged generation evaluation, strict mypy/type backlog, secret/dependency scans, browser E2E and deployment quotas/retention/provider governance. No PostgreSQL seed/migration or external call was executed. Offline/API source is not production acceptance.

## Copilot reproducible evaluation slice — 2026-12-14

Implemented sealed version 1.0.0 with 32 development and 32 final questions, nine categories per split, 90 mechanically verified source references, evaluation-only conflict/access fixtures, deterministic independent span/citation/guard scoring, repeated local timing and JSON/CSV/Markdown exports. Runtime queries contain no gold answers. Human-review imports bind exact question/context/run hashes and cannot grade offline excerpts; generation-dependent metrics remain null without generated artifacts and reviews. No new service, schema migration or production retrieval change.

Available regression suite: **675 passed / five skipped (2.33 s)**. Final offline macro recall@6 **82.67%**, precision@6 **24%** (K slots); excerpt correctness **32/63**, provenance **63/63**, strict unsupported abstention **3/3**, denial **2/2**, prompt guard **1/2**. One guard bypass and retrieval misses remain visible. No external model calls; generated-answer correctness, completeness, groundedness and overall appropriate abstention are **Not measured**. [RAG_EVALUATION.md](../evaluation/RAG_EVALUATION.md), docs/verification-rag-evaluation.md and PROJECT_METRICS.md retain evidence. ADR-053–055.

Offline evaluation deliverables are implemented, not overall RAG/runtime acceptance. The inspected final set is consumed: improve retrieval/input guards using development cases, then create a new final version. Next gates: complete backend/PostgreSQL/type-check environment, live authenticated ACL tests, authorized provider execution with actual end-to-end timings and independent human adjudication. Earlier blocked phase gates remain open.

## Follow-up type-check maintenance — 2026-12-14

Addressed the supplied 43-error/15-file diagnostic list in source: explicit registry/container/page/snapshot/history types, distinct branch variables, missing-run guard, authorized finding reuse, enum assignments, SecretStr construction and Pydantic mypy integration with typed constructors. Strict mode remains enabled; only named untyped scientific import boundaries are configured. Control definition version is 3 to preserve the existing source-hash immutability contract; no schema change.

Actual checks: requested Ruff scope and 153-file format check passed; **676 available regression tests passed / five skipped (2.31 s)**; syntax/whitespace passed. Mypy is missing; full backend tests cannot load FastAPI; installation failed DNS. Two backend missing-run regression cases are authored, unexecuted. Do not mark the static-check gate or the 43 errors resolved by execution until complete CI passes. See [verification-type-safety-43.md](../verification-type-safety-43.md). Next: rerun strict mypy/full nonintegration suite with installed backend/ML dependencies. Preserve existing RAG final results as historical evidence after parser annotation changes; no final-set tuning occurred.

## AI model governance slice — 2026-12-14

Implemented a NIST AI RMF 1.0-inspired Govern/Map/Measure/Manage module: explicit per-version ownership/context/policy enrollment, five-state lifecycle, independent contributor-aware review, immutable events, AI risk/incident ownership and mitigation, due-date/inference gates, canonical-source PSI/missingness monitoring, APIs, model card template and shifted-feature CLI. Existing trusted artifact/evaluation/MLflow/anomaly review foundations are reused. Revision 0012 adds three tables/nine FKs/nine indexes/two uniques/fourteen checks; source totals 62/173/187/85/167. No old migration or status backfill.

Actual selected checks: **753 passed/five skipped (2.26 s)**, including 64 pure governance cases; lint/syntax/whitespace passed. Drift demo generated three 2,000-row synthetic feature cohorts: stable PSI .014433/.032072, shifted PSI 3.633899/3.419855 at .25. No model performance loss measured. Evidence: AI_GOVERNANCE.md, docs/verification-ai-governance.md, PROJECT_METRICS.md; ADR-056–059.

Source/offline acceptance only. FastAPI/PostgreSQL/mapper/grants/rollback/concurrency/HTTP and mypy remain unverified in the incomplete local environment. Previously approved unenrolled models now fail inference until explicit enrollment and independent governance approval; legacy CLI approval/retirement redirects operators to the new workflow. No automatic promotion, retroactive approval, scheduler, frontend governance screen, new service or regulatory certification. Next restore the backend environment, execute 0012 and authorization/transaction gates, then independently review real model/evaluation artifacts and representative monitoring windows.

## Executive Dashboard — 2026-12-15

Added the 15-KPI analytics source, five date/scope indexes in migration 0013, dashboard charts and drill-down navigation. KPI definitions and limitations are in KPI_DICTIONARY.md. Local verification: 897 non-integration Python tests passed, four skipped; 65 frontend tests, 11 fixture-backed browser journeys, production build, lint and mypy passed. PostgreSQL integration, response-time measurement, migration application and invoice-to-SQL reconciliation remain open acceptance gates.

## Frontend workflow integration — 2026-12-16

Implemented API-backed transaction pagination/search/detail, anomaly runs/scores/review entry points, control execution/history/evidence and a risk-control matrix, data-quality upload/validation/lineage, risk register search/forms/assessments/actions, audit engagement/finding views and actions, remediation progress/verification, Copilot history and uncertainty states, document upload/index/source access, model cards/metric charts/approval actions, and user role management. Existing heatmap, reports, settings and audit-log views remain integrated. Zod validates new mutation forms; backend validation and scope checks remain authoritative. No new schema revision or fabricated metrics were added.

Local checks: production build and ESLint pass; 66 Vitest tests pass; 15 Playwright journeys with synthetic browser fixtures pass; 901 non-integration Python tests pass with four skipped. These are not live PostgreSQL acceptance. New write workflows, file ingestion, evidence download, independent review conflicts and model approvals need authenticated HTTP/PostgreSQL tests with seeded synthetic data. Current model metric charts plot returned measurements; some workflow panels still show generic structured data rather than a tailored visualization. Data-quality validation history is discoverable after an upload in the current session; the backend has no upload-list endpoint. See docs/verification-frontend-workflows.md.

Reporting phase update (2026-12-16): PDF engagement reports, eight CSV/XLSX export kinds, scoped download UI, five analytical SQL views (revision 0014), synthetic reconciled sample and reporting/Power BI guides are implemented in source. File parser, injection, permission-allowlist, and Decimal reconciliation tests pass; frontend production build passes. Migrated PostgreSQL/HTTP verification, reporting-role view grants, high-volume performance, and native Power BI artifact remain open acceptance gates.

## Review update, 2026-12-17

Revision 0015 restricts reporting privileges. [Pytest, Vitest and Playwright](../../TEST_REPORT.md) finished with 1,069 passing cases including 47 PostgreSQL integration checks and three live browser journeys. The [performance report](../release/PERFORMANCE_REPORT.md) records eight workload categories with separate SQL and worker timings. [Security findings](../release/SECURITY_REVIEW.md) include corrections to scope enforcement, input handling and dependency versions. Open release checks include the Compose target, deployment and container security, concurrent load, additional live write journeys, wider browser coverage and provider evaluation. Local results do not close those gates.

## Deployment preparation

The container and CI configuration is implemented. The clean source export passed the locked dependency installs, local database migration and synthetic seeding, API and worker startup, browser journeys and the frontend production build. The release gate remains open for executing the Compose jobs on a Docker host and verifying the deployed TLS edge, persistence and restore procedure. See [deployment evidence](../operations/DEPLOYMENT.md#verification) and [operations](../operations/OPERATIONS.md).

## Prior local verification · 18 December 2026 IST

- Completed the local source, schema, route and authorization inventory. Corrected control exposure and versioning, ML label joins, date selection, indicators, review permissions, model evidence display and quotation release.
- Executed the locked build, three test frameworks, generated population, control and model evaluations, both policy splits, benchmarks and native restore. The [generated ledger](../../PROJECT_METRICS.md) is authoritative for this snapshot.
- Prepared [case study](../audit/CONSULTING_CASE_STUDY.md), [interview questions](../portfolio/INTERVIEW_PREPARATION.md), [demo](../portfolio/DEMO_SCRIPT.md) and [CV material](../portfolio/CV_BULLETS.md).
- Local synthetic demonstration accepted. Production acceptance stays open for the [release gates](../../RELEASE_READINESS.md), including container verification, missing comparison data, capacity and independent review.

## Phase 6 review · 18 December 2026 IST

**Hold.** The local endpoint, role, test-count, reconciliation and restore checks met their numerical targets. The mixed in-process NF07 check and the offline NF08 timing met the stated limits. [Current measurements](../../PROJECT_METRICS.md) · [Container evidence](../release/container-review.json)

- Corrected missing coverage and history handling, checked deterministic scoped pagination, verified restoration against the live log and measured concurrent traffic and peak memory. The local container checks supersede the earlier Docker availability limitation.
- Acceptance remains open for image vulnerability treatment, actual hosted CI artifacts, upgrade and recovery rehearsal, complete KRI definitions and evidence, missing rule populations, report contract alignment, accessibility and independent multi-role review.
- Keep the local demonstration isolated. No phase transition, external deployment or approval occurred. See the [criterion review](../release/REVIEW_REPORT.md).

## Final audit · 18 December 2026 IST

**Phase 6 remains open. Production release is blocked.** The [twenty-area review](../release/FINAL_AUDIT_REPORT.md) maps the seven actual phases to requirements and records the limits of verification. Use the [current ledger](../../PROJECT_METRICS.md) for measurements. Earlier dated entries describe their original environments.

- Closed the conflicting task-creation grant. Verified separate author, control owner and reviewer accounts through evidence-backed closure and engagement completion. The browser also completed assessment after evidence and control mapping.
- Verified 1,109 cases across the full local suites. The final production Compose smoke check reached migration 0015 on PostgreSQL 17.12. [Container advisories](../release/final-security.json) still prevent release.
- Reconciled the 312 RC-006 misses to header-only changes detected by RC-004. Retain the published reference and have the control owner adjudicate its alignment before any change. Complete the missing KRI definitions, data coverage, reporting contracts and release gates before acceptance. No phase advancement.

## 20 December 2026 IST · Phase 6 follow-up

**Hold production. No phase advancement.** See the [updated audit](../release/FINAL_AUDIT_REPORT.md), [evidence](../../PROJECT_METRICS.md) and [security disposition](../release/SECURITY_REVIEW.md).

1. Refreshed supported build images, applied signed upgrades, rebuilt production containers and rescanned every runtime. One critical and 130 high findings remain.
2. Added synthetic identity history and employee token evidence. Exercised all 20 persisted controls on 100,000 invoices with independent SQL reference sets and a hand-authored query test. Corrected RC-006 header coverage and separated RC-007 release and RC-019 timing duties.
3. Replayed invoice-time classification with 22 features, training-only candidate weights and validation-only threshold choice. Keep model approval withheld.
4. Tested local hybrid semantic retrieval and the weak-overlap abstention safeguard. External generation remains unmeasured. A new independent question set is needed.
5. Verified 15 period KRIs, scope-aware transaction totals, replayable report jobs and authorized downloads. Confirm client-specific exemptions, retention, retries and incident recovery before wider rollout.
6. Reconciled 1,126 passed cases, measured the serial persisted worker suite at 268.602 seconds and verified migration 0017 on private production Compose. Remaining gates include security remediation, hosted CI, cross-host recovery, TLS, workload testing, accessibility and stakeholder acceptance.

## Portfolio preparation · 20 December 2026 IST

Phase 6 stays open. Production remains on HOLD. [Local verification and pending gates](../operations/DEPLOYMENT_CHECKLIST.md) cover six workstreams.

1. Compared GitHub history, reviewed local changes, ignored private artifacts and checked credentials.
2. Isolated the Vercel Hobby build and SPA fallback at repository root.
3. Reconciled public synthetic data and implemented read-only exploration and PDF download.
4. Measured cold API starts locally. Defer Render and managed PostgreSQL rollout.
5. Reviewed signed package candidates and all four medium Bandit findings. Container approval remains blocked.
6. Replayed the 1,126 application cases and six static cases. Hosted validation awaits approval.

## GitHub review · 25 December 2026 IST

Organized the technical guides by subject, added an invoice investigation to the quickstart and separated archived measurements from current CI. Corrected the ML threshold typing and the scikit-learn import boundary. Frontend tests now wait for initial route focus and allow for lazy imports on shared runners. These maintenance changes leave Phase 6 in review. The [release assessment](../../RELEASE_READINESS.md) still applies.

## Backend remediation · 25 December 2026 IST

The [remediation report](../release/WORKER_REMEDIATION.md) records the two-architecture image audit, application scan and worker verification. Retain the earlier reports as historical results. No hosted backend rollout is part of this work.

## Singapore demo and Render preparation · 26 December 2026 IST

The [five-minute demo](../portfolio/DEMO_SCRIPT.md) ledger was loaded once in Singapore and reconciled to the reporting view. The [Render trial](../operations/RENDER_DEPLOYMENT.md) limits ingress to two operational checks. Local verification covered the database-backed readiness handler and denied routes. Hosted startup, TLS from Render, resource use and recovery remain unverified. Keep business routes private and the static portfolio independent.
