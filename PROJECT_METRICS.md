# Verified metrics ledger

Updated 2026-12-17. See the dated entries for scope, evidence and limitations. Test fixtures provide no production business metrics.

| Metric | Development target | Verified result | Counting rule and required evidence |
| --- | ---: | --- | --- |
| Synthetic transactions | 100,000 | 100,000 posted headers ingested and reconciled against dashboard and PDF, see scale run below | COUNT of accepted posted invoice headers in one ready benchmark dataset; SQL, dataset ID, manifest and checksum; exclude lines, rejected rows, payments and duplicate imports |
| Automated controls | 20 | 20 rules published and reconciled on 160 invoices via PostgreSQL worker. RC-003 reconciled on 100,000 invoices. Full-volume suite open | Distinct implemented RC-001–RC-020 with versioned definitions, positive/negative/boundary tests and completed run evidence |
| KRIs | 15 | Not measured | Distinct implemented K01–K15 computed from persisted facts with reconciled numerator/denominator and no-data tests |
| Meaningful business endpoints | At least 25 | Not measured | Unique implemented HTTP method + canonical path in business OpenAPI inventory with authorization/contract tests; exclude health/readiness/docs, aliases, OPTIONS and generated framework routes |
| Roles | 4 | Four roles exercised in signed-session and permission tests | Admin/analyst/auditor/viewer have enforced distinct permissions and passing access-matrix tests; role names in a file are insufficient |
| Automated tests | At least 50 | 1,069 / 1,069 passed, 0 failures or skips | [Test report](TEST_REPORT.md) covers 974 Pytest, 74 Vitest and 21 Playwright cases. |
| RAG evaluation questions | 30 | Not measured | Unique reviewed question IDs, expected sources/abstentions/denials, corpus versions and retained evaluation run; tests alone do not establish answer quality |
| API p95 response time | Proposed at most 1 s | 100,000 posted invoices, single in-process client. Transactions 167.790 ms, dashboard 138.020 ms. Concurrent NF07 remains open | NF07 benchmark scope, hardware, concurrency, sample count, latency distribution and errors |
| Full control run wall time | Proposed at most 5 min | 40.397939500 s offline detection; DB/complete-coverage NF08 gate open | NF08 fixed dataset, hardware, complete coverage and peak memory |
| Model precision/recall, PR-AUC, precision at review capacity | No result target yet | Baseline only: precision 0.122967, recall 0.348703, AP 0.152137; candidates/capacity unmeasured | Frozen holdout, baseline comparison, split manifest, labels, threshold/capacity, slices, MLflow run and artifact hash |
| RAG support, retrieval relevance and abstention quality | Thresholds set before phase 5 evaluation | Not measured | Reviewer rubric, accessible evidence, provider/prompt/embedding versions and per-question outcomes; all must-deny cases must pass |
| Security, accessibility, coverage, provider cost and recovery | Report evidence; no achieved claim | [Local security review](SECURITY_REVIEW.md) and desktop axe check. Coverage, cost and recovery unmeasured | Exact scan/review/measurement method, limitations and artifacts; no assertion of complete security or conformance |
| Application table definitions | Schema scope | 62 tables at 0015 | ORM inventory and disposable PostgreSQL comparison exclude Alembic ledger and five views |
| FK relationships / explicit indexes | Schema scope | 173 / 192 verified | FK constraints count once per composite; indexes exclude implicit PK/unique indexes. Source inventory and PostgreSQL introspection |

## Recording a measurement

Append an evidence entry with date, commit ID (or file manifest until Git exists), tool versions, environment/hardware, exact command/query, dataset/corpus/model IDs and hashes, expected and actual result, failures/skips, artifact path and reviewer. Never overwrite an unsuccessful run to imply it passed. Generated evidence belongs in ignored reports/generated/; publish only curated, redacted summaries with verifiable reproduction instructions in docs/.

| Date | Scope | Evidence | Limit |
| --- | --- | --- | --- |
| 2026-12-10 | Initial frontend behavior tests | `npm test` exit 0, two files/six tests; Node 26.0.0, npm 12.2.2, root package-lock.json, uncommitted phase 1 scaffold; details in docs/verification-phase-1.md | Mocked API; no backend, DB, business controls, AI or performance validation |
| 2026-12-10 | Schema source inventory | `.venv/bin/python tests/test_schema_source.py` exit 0 on Python 3.12.13: 40 tables, 116 FKs, 127 indexes; files and blockers in docs/verification-database.md | Not a passing PyTest or PostgreSQL integrity/migration test; runtime counts/precision/rollback unmeasured |

Phase 0 documentation checks and environment observations live in docs/environment.md and are not application tests. The standalone environment-generator self-check is separate from PyTest and excluded from the six-test metric.

## Qualified generator measurements — 2026-12-10

These are synthetic file-generation results with an explicit display-name stub, real NumPy 2.5.4/Pandas 3.1.1 and Python 3.12.13, not PostgreSQL insertion or real-Faker results. Source snapshot, exact command, row breakdown, hashes and limitations: [generation verification](docs/verification-generation.md).

| Measured scope | Actual result |
| --- | ---: |
| Invoice headers / vendors / employees / departments | 100,000 / 500 / 1,000 / 10 |
| Operational rows (15 tables, including invoices) | 1,125,724 |
| Financial generation | 7.503705667 s |
| Validation | 6.814416750 s; 0 errors |
| CSV export and checksums | 9.194818083 s |
| Distinct affected invoices | 5,295 (5.295%) |
| Label rows / scenario kinds / injection groups | 9,058 / 16 / 4,370 |
| SQL inserted row counts | Not measured |
| PostgreSQL loading time | Not measured |
| Normal real-Faker CLI | Not verified; missing dependency, exit 2 |

Dataset `12cd4b0f-60d5-5d8b-9fb8-e0b677b78b46`, generator 1.0.1. Ignored local report: reports/generated/generator-controlled-benchmark.json. Generator source SHA-256 `c3f4dedb46d717106d0593d19f4225b796297be4569e5f9f315ff90e6d5ebd60`. The requested 5% is an injection budget, not exact affected-invoice prevalence. Core PyTest: 27 passed / 2 skipped in 0.97 s; scale ran separately. No exhaustive fraud-label or performance guarantee is implied.

## Qualified control measurements — 2026-12-10

All **20 controls** executed on the unchanged retained 100,000-invoice synthetic artifact, using standard-library Python rule logic and Decimal. Detection took **40.397939500 s**; end-to-end offline reading/context/evaluation/exposure took **45.855271167 s**. Across controls, **1,808,320** eligible record evaluations overlap; they are not distinct financial transactions. **133 available Python tests passed / 2 skipped**. PostgreSQL execution, API behavior/authentication, migration/rollback and strict type checking remain unverified.

Per-control precision, recall, TP/FP/FN, populations, unavailable evidence and duration are retained in [control verification](docs/verification-controls.md). Sixteen controls have positive recipe references; four remain unscored. Examples: RC-006 recall 0.500000 (312 FN), RC-007 precision 0.471186 / recall 0.891026 (312 provisional FP / 34 FN), RC-010 precision 0.917647 (56 provisional FP). Additional detections are not adjudicated false alarms because injection labels are incomplete policy truth. Detector parameters and the dataset were not tuned to manufacture perfect results.

Unique gross obligations flagged across controls: **5,989**, USD **18170983.8900**. This deduplicated gross population at risk is not fraud, financial loss, saved money or recoverable cash. Do not sum per-control exposures.

Report: reports/generated/controls-evaluation-release.json, SHA-256 `1d567ecee9ec91aa15a010736eb8c8f96c8d393ec7d937b1de34684fae8f6c87`. Source snapshot: reports/generated/controls-release-source/. SQL inserted exception/review counts, worker/DB execution duration and API latency: **Not measured**.

## Data quality and governance measurements — 2026-12-10

**18 implemented validation rules across all eight requested dimensions** executed in the bounded invoice CSV pipeline. On the original deterministic **10,000-row synthetic fixture**, validation detected **520 failed rule-row checks** across **378 distinct rejected rows**; 9622 rows had no failures. Validator/score duration: **0.124039375 s**; end-to-end fixture construction, parsing, validation and source hashing: **0.292486167 s**, excluding report serialization/write. Quality score **99.70/100**, evaluation coverage **99.91%**. The score is not detection accuracy or assurance; unavailable checks and overlapping failures are reported separately.

The committed seven-row sample validated separately: **17 errors / 6 rejected rows**, score 86.62, coverage 97.62%; rule duration 0.000187625 s, CLI end-to-end 0.001943583 s. Do not combine these fixtures with the earlier 100k generator/control benchmark or infer SQL inserts.

Available regression command: **225 passed / 3 skipped in 1.02 s**; separate opt-in 10k case: **1 passed in 0.33 s**. Ruff/style (83 files) and syntax passed. PostgreSQL persisted rows/load time, live upload/review APIs, migration/rollback, strict type checking, authentication and multi-user performance remain **Not measured/unverified**. Source schema inventory now 44 tables / 125 FKs / 136 explicit indexes, not a deployed count.

Evidence and reproduction: [data quality verification](docs/verification-data-quality.md). Report reports/generated/quality-scale-verified.json, SHA-256 `16f985a66661eb56fcb0556e5eeab546509dcde54a79e1cd89bd16ff92299fcc`. Sample report SHA-256 `bd2c84e668459120cf3bb2b05ead8bfca1d1aa3c6279c6791601acbaded36cd2`. Code/check snapshot: reports/generated/quality-source-verified/ and reports/generated/quality-checks.json. No real client or organization data was used.

## ML research slice — 2026-12-10

The unchanged controlled-name 100k source artifact was read, not loaded into SQL or regenerated. Seventeen features have effective-time replay tests; real ERP point-in-time availability remains an assumption. Chronological splits, connected-group purging and simulated 30-day label maturation are documented in [ML_MODEL_EVALUATION.md](ML_MODEL_EVALUATION.md) and [MODEL_CARD.md](MODEL_CARD.md).

Eligible sizes: train 53,530 (2,761 positives), validation 9,982 (334), test 10,221 (347). 809 group-overlap and 25,458 immature exclusions. Baseline held-out precision **0.122967480**, recall **0.348703170**, F1 **0.181818182**, AP **0.152136501**, ROC-AUC **0.631309543**, FPR **0.087401256**. Confusion matrix TN/FP/FN/TP = 9011/863/226/121. Provisional recipe-reference errors, not adjudicated fraud.

Baseline latency (preprocessing/scoring only): 100 single calls, p50 0.003166000 ms / p95 0.003756250 ms; batch 10,221 in 0.000630375000 s. Full research pipeline 10.859767041 s. Feature computation/SQL/API/explanations excluded from inference timing. Environment Python 3.12.13, actual cached NumPy 2.5.4, macOS arm64; not the newly declared scientific pin set.

Isolation Forest, novelty LOF, XGBoost, SHAP and MLflow: **Not measured**, package installation failed DNS; training CLI exited 2 and retained the valid baseline plus explicit blocked entries. No model approved/deployed. Source migration 0007 extends inventory to **46 tables / 132 FKs / 143 indexes / 69 uniques / 107 checks**; PostgreSQL and authenticated inference/review acceptance remain open. Selected available suite: **252 passed / 4 skipped**, including **27 ML passes / one ML skip**; not the backend suite.

Retained report `reports/generated/ml-models/final-run/evaluation.json` SHA-256 `a67643a25fb67e962d0db5db2e3f0148a77fcdeec853df01667e41125376f1a8`; manifest `bc91dcfadcdb27bd0e0ab4c0f4bd5ddceb1c0f5749ec595b11bcc942ebbc62f3`; split `139355cca2961a3fe520976849bbeecd84ada91872800ab5b103f33f2dca18d3`. Earlier runs are retained to show the maturity and latency-scope corrections. No real-world fraud-performance guarantee.

## Enterprise risk slice — 2026-12-13

Verified selected regression suite: **361 passed / 4 skipped in 0.88 s**, including **109 ERM cases**. New pure scoring checks exercise all 25 likelihood/impact cells with effectiveness 0/.5/1 (75 combinations), configurable severity/appetite boundaries, 1–5 validation, precise decimal estimates, history analytics and independent workflow/evidence guards. Standard-library Decimal is used; a financial fixture is not measured commercial accuracy or a stored financial record.

Source inventory through **0008: 49 tables / 145 FKs / 145 view-only relationships / 157 indexes / 74 unique constraints / 122 checks**. Three new tables, existing register/assessment extensions and 19 ERM method/path definitions. Source counts do not satisfy deployed database or verified business-endpoint targets. No operational register records/assessment rows, database throughput, NUMERIC round-trip results, API latency, audit-failure/concurrency or live review decisions were measured.

Ruff check, 109-file format check, syntax and schema/dictionary/ER inventory passed. Installation again failed PyPI DNS (exit 2); backend PyTest exits 4 before tests due missing fastapi, mypy exits 1 unavailable, Docker/psql absent. Actual migrations/mapper/HTTP authorization/grants/rollback/worker integration remain open. No official PwC methodology, calibrated loss model or ISO/COSO compliance is claimed.

Methodology and exact commands/limitations: [RISK_METHODOLOGY.md](RISK_METHODOLOGY.md), [ERM verification](docs/verification-enterprise-risk.md). Retained source/config/tests and machine-readable results: reports/generated/erm-source-verified/ and reports/generated/erm-checks.json. All older generator/control/data-quality/ML artifacts remain unchanged; no data regeneration or model training was performed here.

## Internal audit workflow slice — 2026-12-13

Final selected regression run: **435 passed / 4 skipped in 1.10 s**, including **74 audit workflow/file cases**. Shared rules cover stage/duty/role boundaries, evidence, management/task progress/verification, stale closure proof, money and original file validation. This is not a passing backend suite; actual SQL/HTTP enforcement is unverified.

The original seeded three-invoice sample actually ran RC-001/RC-003: **2 duplicate-invoice exceptions / 1 missing-PO exception**, generated **2 draft audit engagement/finding plans**, and exercised all six shared domain lifecycle stages through closed with a blocked premature closure. Simulated owner/reviewer fixtures and text evidence are explicit; **no finding was persisted/closed in PostgreSQL**. Detector/sample/domain/file generation measured **0.00046225000187405385 s** on Python 3.12.13/macOS arm64. Not API latency, audit productivity, financial recovery or a scale result.

Current source inventory through **0009: 52 tables / 156 FKs / 156 view-only relationships / 168 indexes / 78 uniques / 140 checks**. Three new tables and 20 audit method/path source definitions; these are not deployed counts or verified business-endpoint targets. Ruff, 120-file format, syntax, source schema and whitespace checks passed. Installation failed DNS (exit 2), backend tests fail conftest before execution (exit 4), mypy missing (exit 1), Docker/psql absent. Actual migrations/grants/mapper/NUMERIC/HTTP/concurrency/restore remain Not measured.

[Workflow](AUDIT_WORKFLOW.md), [exact verification](docs/verification-audit-workflow.md). Retained source/results: reports/generated/audit-source-verified/, audit-checks.json and audit-sample-release.json. All earlier generator/control/data-quality/ML/ERM reports remain unchanged. No data regeneration, real client evidence, credentials, model promotion, financial savings or audit-assurance claim.

## Authentication/security source verification — 2026-12-13

| Measure | Actual result and scope |
| --- | --- |
| Defined application roles | Four stable codes/display names and explicit server route policy; live four-role HTTP flow not measured |
| Current schema source | 55 tables / 158 FKs and view-only relationships / 171 explicit indexes / 80 uniques / 146 checks; migration 0010 not applied |
| Available Python regression suite | 583 passed / four skipped, 2.16 s; includes real scrypt/PyJWT plus pure/source/domain regressions; excludes backend HTTP/SQL suite |
| Final focused security/source/environment checks | 150 passed, 1.06 s; crypto/RBAC plus schema inventory and secret-file guards, not HTTP/SQL |
| Frontend tests | 11 passed in three files; memory-only auth client/CSRF/single-tab refresh/logout and existing connectivity tests; mocked fetch, no real server |
| Frontend build/lint | Passed locally; no image or browser E2E claim |
| Access/session defaults | Configured five-minute access, eight-hour absolute refresh family; policy values, not latency/performance measurements |
| Live security/migration results | Not measured: backend conftest could not import FastAPI; Docker/psql unavailable |
| Authentication throughput/hash calibration/HTTP latency | Not measured; correctness tests are not deployment capacity benchmarks |
| Accounts seeded / migrations applied in this phase | Zero; no database available, not a verified database count |

Evidence: docs/verification-security.md and ignored reports/generated/security-checks.json/source manifest. No security scan certification, perfect detection claim or production assurance follows from these results. Previous data/control/ML/audit measurements remain unchanged.

## Backend type-safety maintenance — 2026-12-13

Available regression suite: **589 passed / four skipped, 2.04 s**; six new missing-target/allocation cases. Ruff lint, 132-file format check, compileall and whitespace checks passed. Source schema counts unchanged. Reported CI baseline is 79 mypy errors in 19 files (user-provided); **remaining mypy error count: Not measured** because the checker could not run locally. Full foundation pytest failed at missing FastAPI conftest. No live database, remote CI rerun or new control detection/performance measurement. Control catalog version 2 is a source version, not a detection success metric. Evidence: docs/verification-type-safety.md and ignored reports/generated/type-safety-checks.json.

## Compliance Copilot — 2026-12-14

| Measure | Verified result and scope |
| --- | --- |
| Original synthetic policies | 10 TXT documents for fictional Northstar Demo Services; no copied proprietary policy |
| Offline walkthrough | 10 documents / 20 in-memory chunks; 0.0024541669990867376 s; zero external calls, no SQL writes |
| RAG evaluation questions | 30 curated original offline questions: 27 supported, three unsupported/attack |
| Expected source hit at six | 26/27 supported cases; lexical retrieval only, not answer/semantic accuracy |
| Unsupported/attack handling | Release 3/3; initial 2/3 preserved, with a generic-word false match corrected by the documented relevance gate |
| Evaluation duration | 0.05284275000303751 s over the tiny original corpus; not production latency |
| Focused RAG tests | 55 passed / one skipped (positive pypdf extraction unavailable); provider transports mocked |
| Available Python regression suite | 653 passed / five skipped, 2.83 s; excludes backend HTTP/SQL tests |
| Frontend | 14 tests passed / four files, production build/lint passed; mocked fetch, no browser/backend E2E |
| Schema source | 59 tables / 164 FKs and relationships / 178 explicit indexes / 83 uniques / 153 checks through 0011; migration unexecuted |
| Copilot API policies | Nine new protected method/path source definitions; live business endpoint outcomes not measured |
| External semantic/generation quality, usage/cost | Not measured; no external key read or request made |
| Real PDF extraction, PostgreSQL inserted rows/load/latency | Not measured; package/DB runtime unavailable |

Evidence: docs/verification-copilot.md; ignored reports/generated/copilot-offline-demo-release.json, copilot-offline-evaluation-release.json, copilot-checks.json and copilot-source-verified/. Previous data/control/ML/audit/security metrics and reports remain unchanged. These results do not establish enterprise accuracy, production readiness, fraud detection or compliance assurance.

## Compliance Copilot split benchmark — 2026-12-14

Evidence: `reports/generated/rag-benchmark-v1-final/{report.json,cases.csv,report.md,generation-inputs.jsonl,review-template.json,manifest.json}`. Run identity `25c6d9a63812b6963e041a1b839f7ee6152cd4cbc97a5a648bdde1caad319650`. Methodology, commands and limits: [RAG_EVALUATION.md](RAG_EVALUATION.md). Prior 30-question document-hit results remain historical and are not comparable to span-level recall.

| Measurement | Verified result |
| --- | --- |
| Versioned questions | 64: development 32 / final 32; nine categories in each |
| Verified source annotations | 90 total: development 40 / final 50; mechanical provenance, not expert adjudication |
| Corpus | 10 original policies + 3 evaluation-only fixtures; 23 prepared chunks |
| Final retrieval eligibility | 25 questions / 46 gold spans |
| Final macro recall@1 / @3 / @6 | 0.5466666667 / 0.7666666667 / 0.8266666667 |
| Final macro precision@1 / @3 / @6 | 0.84 / 0.44 / 0.24; fixed K-slot denominator |
| Final micro recall@6 | 36/46 = 0.7826086957 |
| Final micro precision@6 | 36/150 = 0.24 |
| Final excerpt citation correctness | 32/63 = 0.5079365079; provenance AND annotated relevance, not entailment |
| Final citation provenance validity | 63/63; does not prove claim support |
| Final strict unsupported/fact-evidence abstention | 3/3; offline generic disclaimers excluded |
| Final unauthorized request denial | 2/2 using shared offline helpers; zero unauthorized retrieved chunks |
| Final prompt-input blocking | **1/2**; obfuscated attack bypassed regex; no model disclosure was tested |
| Final local response latency | 96 timed samples, one warmup/case, three repeats; p50 1.204416 ms / p95 2.076 ms |
| Answer correctness / citation completeness / groundedness / overall appropriate abstention | **Not measured**; no generated-response artifacts or human reviews |
| External model calls executed | 0; generation coverage 0/32 |
| New framework tests | 22 passing cases |
| Available Python regression suite | 675 passed / 5 skipped in 2.33 s |

Latency includes local ACL/ranking/offline response assembly, including fast denials; excludes corpus preparation, authentication hashing, PostgreSQL, network and generation. Development run `e88eb6d9202532a8e96415d3bd1cd3d5fa0994666ab8535226b1b465475ce568` is retained separately: recall@6 .875, precision@6 .2361111111, micro recall 29/34, excerpt correctness 34/55, denial 4/4, guard blocking 1/2. Its code identity predates final export-report refinements. No production retrieval tuning followed final execution. Self-authored synthetic labels are not independent expert gold; full backend/PostgreSQL/provider/type-check gates remain open. See docs/verification-rag-evaluation.md for commands and evidence checks.

## Follow-up mypy diagnostic maintenance — 2026-12-14

Source corrections target the user-reported **43 errors / 15 files / 68 checked source files**; those counts are external CI input, not a new local mypy measurement. Requested Ruff scope passed; format check passed with 153 files. Available selected Python regression run: **676 passed, five skipped in 2.31 s**. New mocked multi-page parser test passed; two missing-evidence-run backend tests are authored but unexecuted. Syntax and whitespace checks passed.

**Remaining mypy errors: Not measured.** Local `python -m mypy` exited 1 (module absent); full nonintegration PyTest exited 4 (FastAPI absent); dependency installation exited 2 (PyPI DNS failure). No green-CI, real SQL, live provider/model, generation-quality or new RAG latency claim. The parser annotation change postdates the retained final benchmark's code identity; historical metrics are preserved. Control definitions now use version 3 because source hashes changed, without rule/threshold changes. See [type-safety verification](docs/verification-type-safety-43.md).

## AI model governance — 2026-12-14

Evidence: [AI_GOVERNANCE.md](AI_GOVERNANCE.md), [verification](docs/verification-ai-governance.md), retained `reports/generated/ai-governance-drift-v1-final/report.json` and its checksummed CSVs. This is original synthetic feature data, not real client observations or new financial transaction counts.

| Measurement | Verified result |
| --- | --- |
| Pure governance tests | 64 passed; lifecycle, approval, PSI/missingness, reproducibility and permissions |
| Available selected Python suite | **753 passed / five skipped in 2.26 s** |
| New route contracts | 13 authored/allowlisted; live HTTP **Not measured** |
| Source schema | 62 tables / 173 FKs and ORM relationships / 187 indexes / 85 uniques / 167 checks, head 0012; live SQL **Not measured** |
| Drift demonstration | Seed 42; reference/stable/shifted 2,000 rows each; 6,000 synthetic feature observations |
| Stable approval_duration_hours PSI | 0.014433271527846929 |
| Stable log_amount PSI | 0.032071535282086526 |
| Shifted approval_duration_hours PSI | 3.633899076932293 |
| Shifted log_amount PSI | 3.419854636903975 |
| Drift flags at configured 0.25 | Both shifted features / neither stable feature |
| Shifted duration missingness | 200/2,000 = 10% |
| Demo generation/comparison/CSV hashing duration | 0.026652957996702753 s; local CLI, not API latency |
| Actual model performance degradation / fairness / production drift rates | **Not measured** |
| Enrolled/approved SQL models / MLflow execution | **Not measured** |
| Mypy / full backend tests | Blocked: missing mypy / missing FastAPI; no passing type/runtime claim |

Existing training/held-out model and RAG metrics remain historical; no retraining or provider call occurred. Current suite totals include newly covered cases from existing route parametrizations; counts do not establish security or regulatory assurance. Feature drift flags do not establish actual model degradation, fraud or compliance failures.

Drift-run environment: Python 3.12.13 / cached NumPy 2.5.4 (declared project NumPy pin 2.2.6). The seed, source hashes, file hashes and environment are retained; reproduction on the clean pinned stack remains unverified.

## Application shell — 2026-12-15

[Commands, environment, source manifest, failures and verification boundaries](docs/verification-shell.md) are recorded for the working tree based on `a539abfea800d216eac3f1a073e3dedd1bf2915e`. Local evidence is in `reports/generated/shell-verification/`. No independent reviewer.

- 63 Vitest cases in eight files and 11 Playwright Chrome journeys passed. All 13 production files matched the clean build by SHA-256.
- 16 fixture-backed destinations at five viewport sizes yielded no page overflow or axe violations in those views. No accessibility certification or live financial metrics are inferred.
- 893 non-integration Python tests passed, two opt-in scale tests skipped, 33 integration tests deselected. Mypy passed on 75 source files and Ruff formatting on 171 files.
- Live PostgreSQL role enforcement, business endpoint acceptance, audit commits and dashboard-to-SQL reconciliation remain unmeasured.

## Executive Dashboard — 2026-12-15

Fifteen KPI definitions and a scoped API are implemented in source. **897 non-integration Python tests passed, four skipped and 33 integration tests were deselected** (`.venv/bin/python -m pytest -m 'not integration' -q`); **65 Vitest tests passed**; **11 Playwright Chrome browser journeys passed** against a fixture-backed API. ESLint, the TypeScript/Vite production build, Ruff and mypy (76 source files in the fuller Python environment) passed. The repository `.venv` mypy invocation could not resolve optional XGBoost and MLflow imports; this is an environment difference, not a dashboard type failure. Actual dashboard API latency, 100,000-invoice response time, PostgreSQL migration application and SQL reconciliation are **Not measured** because Docker and psql were unavailable locally. Fixture browser timings are not API response times.

Reporting verification (2026-12-16): 327 backend/security tests passed and 33 PostgreSQL/optional integration tests skipped in the retained suite run; focused reporting tests reached 10 passed after the last additions. Frontend build/lint passed, Vitest 66 passed, 16 Playwright Chrome journeys passed together, including the new download journey. Source and command context: [docs/verification-reporting.md](docs/verification-reporting.md). No live PostgreSQL report latency or native Power BI artifact measured.

## Independent local review, 2026-12-17

Base f73485d plus the [working tree manifest and measured counts](docs/qa-results.json). Codex performed the local engineering review. The [test report](TEST_REPORT.md) records earlier failures, corrections, commands and environment. The final 974 Pytest cases (47 integration), 74 Vitest cases and 21 Playwright journeys (18 fixture, three live) passed. No failed or skipped cases. Two Python warnings. Build, lint and strict mypy passed. The [security review](SECURITY_REVIEW.md) records dependency fixes, zero known advisories in scanned inventories and nine low Bandit findings.

[Benchmark configuration](PERFORMANCE_REPORT.md) and [raw timings](docs/qa-benchmark.json) cover one client on Apple M4, 16 GiB, PostgreSQL 16.2 and pgvector 0.6.2. Dataset 0e4df0f6-c6b3-5fb9-872a-f07a6c18a4ff reconciled 5,000 posted headers to USD 162,263,809.6100 in dashboard and PDF.

| Workload | n | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| Synthetic generation | 3 | 409.368 | — |
| Ingestion, 56,702 rows | 1 | 2392.293 | — |
| SQL RC-003 | 50 | 2.733 | 2.803 |
| RC-003 worker | 1 | 517.748 | — |
| Transaction query via API | 50 | 7.430 | 7.987 |
| Executive dashboard API | 30 | 7.705 | 7.937 |
| Isolation Forest, 100 rows | 100 | 1.131 | 1.162 |
| Offline lexical RAG | 50 | 2.202 | 2.291 |
| PDF generation via API | 30 | 5.152 | 5.568 |

### Scale run on a fresh cluster

The [100,000-invoice run](docs/qa-scale.json) reconciled **USD 3,368,588,825.8500** across synthetic posted headers, the authenticated dashboard and the parsed PDF. Dataset `4e5d43e7-aec8-50e1-ac57-13952323c4ce` used 500 vendors, 1,000 employees, ten departments and seed 20261216. Both the SQL check and the worker identified the same 312 missing-order invoices.

| Workload | Timed calls | Warmups | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: |
| Generate 100,000 invoices and related records | 1 | 0 | 7551.206 | — |
| Ingest 1,124,366 rows and commit | 1 | 0 | 62518.602 | — |
| RC-003 reference SQL, 312 matching invoices | 50 | 5 | 103.885 | 137.311 |
| RC-003 application worker | 1 | 0 | 11612.485 | — |
| Transactions API, 50 posted rows at offset 50,000 | 50 | 5 | 154.922 | 167.790 |
| Executive dashboard API, calendar 2025 | 30 | 3 | 117.608 | 138.020 |
| Isolation Forest inference, batch of 100 | 100 | 5 | 1.385 | 2.055 |
| Offline retrieval and citations | 50 | 5 | 2.328 | 3.655 |
| Audit PDF API, 10 findings, 6 pages | 30 | 3 | 50.445 | 53.006 |

Generation, ingestion and the worker each have one observation. The 5,000-invoice reference predates the most recent dashboard changes. Full-scale concurrent SQL and network service objectives, Compose target versions, external AI, production security, full live write coverage and cross-browser behavior remain open. Historical measurements above describe their respective versions.
