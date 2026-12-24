# RiskLens AI phase 6 review

Historical review before the expanded browser journeys. Use the [final audit](FINAL_AUDIT_REPORT.md) for current results.

**18 December 2026 IST · Acceptance withheld.** The reviewed build supports an isolated synthetic demonstration. Release and phase progression remain blocked. No public deployment, paid AI call, cloud provisioning or repository publication occurred.

Reviewed the local tree based on `7784f2a`, including untracked additions. Read [engineering instructions](../../AGENTS.md), [roadmap](../engineering/PROJECT_PLAN.md), [requirements](../engineering/REQUIREMENTS.md), [architecture](../engineering/ARCHITECTURE.md), [decisions](../engineering/DECISIONS.md), [security boundaries](../../SECURITY.md) and the [API contract](../api-contract.md). The latest roadmap scope is integrated assurance and portfolio release. The prior phase notes describe earlier snapshots.

## Acceptance decision

| Gate | Result | Basis |
|---|---|---|
| Business APIs and roles | Local threshold met | [Inventory](inventory.md) cross-checked 103 business operations against explicit grants. Four roles were present. Inventory alone cannot verify every combination of role, record and input. |
| Tests and CI | Partial | 1,098 local cases passed, including integration and browser coverage. CI now retains count summaries for 14 days. No hosted Actions execution or retained remote artifact was verified. |
| Playwright and reconciliation | Passed for tested paths | All 16 destinations opened on the live administrator sweep. Browser checks included refresh, navigation, paging, detail, download, evidence and policy lookup. The scale run reconciled 100,000 posted headers and USD 3,368,588,825.8500 with the source, database, dashboard and parsed PDF. |
| NF07 and NF08 | Local timing targets met | Mixed p95 was 261.223 ms for transactions and 360.446 ms for the dashboard. Ten signed-in users made 100 timed requests without failure. All 20 rules executed offline in 34.32 seconds wall time, peak RSS 1,741,553,664 bytes. Only 18 had evaluable input. [Method and limitations](PERFORMANCE_REPORT.md) |
| Security | Blocked | One critical and 123 high package findings remain across the reviewed runtime images. The database image contains the critical libxml2 finding. [Security review](SECURITY_REVIEW.md) · [Affected packages](container-review.json) |
| Deployment and restore | Partial | Both Compose layouts started on loopback. Verified migrations, a restart, a database restore and non-root service identities. No cross-host recovery, in-place extension upgrade, trusted public edge or hosted CI verification. |
| Required artifacts | Partial | [Risk and control matrix](../audit/RISK_CONTROL_MATRIX.md), [model card](../evaluation/MODEL_CARD.md), [dictionary](../../DATA_DICTIONARY.md), [governance documentation](../evaluation/AI_GOVERNANCE.md), [reporting guide](../audit/REPORTING_GUIDE.md) and [demo](../portfolio/DEMO_SCRIPT.md) exist. PDF generation includes recorded management responses. FR15 still calls for a generated Markdown client report. No independent sign-off was evidenced. |

## Implementation reviewed and fixes

- **Finance and risk.** The reviewed changes limit invoice exposure to eligible records, deduplicate obligations, select the latest successful version of each rule and report scoped indicators. This review corrected misleading zero exposure and flag counts when no records could be evaluated. It also replaced the constant missing-history count with scoped event checks. The chart leaves an unavailable monthly count empty and labels it for assistive technology. Genuine measured zeroes remain visible.
- **API and performance.** Transaction paging first applies dataset, department, status and escaped search constraints to ordered keys, then loads details for the selected page. Tests cover offsets, tie ordering, literal wildcard input and unauthorized data. The dashboard loads large summaries only for selected runs.
- **Identity, ML and Copilot.** Reviewed grant alignment, model selection, explanation rows, holdout metrics, null-link exclusions, review boundaries and citation validation. Source excerpts and abstention remain distinct. No evidence of a live provider answer evaluation was used. The collector checked existing ML and retrieval results against recorded source and implementation hashes. This review reused those research runs.
- **Evidence quality.** The collector rejects partial test reports, mismatched live restore records and mismatched timing output. It checks both retrieval splits. The review found no fabricated production API responses in the changed paths. Tests retain clearly isolated fixtures. The invoice identifier placeholder is input guidance. Password-policy examples deny weak inputs. Historical measurements remain separate.
- **Deployment.** Replaced vulnerable runtime bases with digest-pinned versions and applied available package updates. The database starts directly as postgres. The proxy validates its scheme. CI passes only the three required database secrets to bootstrap and retains aggregate counts without uploading raw logs. The test image uses a writable cache under `/tmp`.

## Remaining requirements and architectural differences

1. **Release security.** Triage the remaining image findings, obtain supported fixes or documented risk disposition, repeat scans and verify the rollout environment. Production access through an actual TLS proxy, per-client login throttling and file isolation remain open. No production secrets or real records were used.
2. **Control assurance.** FR07 calls for 15 defined indicators. Three rates are implemented, including a missing-order rate that cannot establish unauthorized purchasing. RC-013 and RC-020 lack employee bank comparison or identity history. RC-006 detected 312 of 624 mapped synthetic positives. Additional exception review is needed. Detection performance covers 16 recipe-referenced rules only.
3. **Contract differences.** The transaction API returns a bounded array with limit and offset. The planned common pagination envelope also includes a total. Downloads read current scoped records synchronously. The earlier contract describes queued report snapshots and Markdown. CSV, XLSX and PDF coverage does not establish those requirements. Deterministic business rules run in Python over database snapshots. The scale SQL comparison covers RC-003 only.
4. **AI and workflow limits.** Independent approval of the research models and generated answer quality remain open. Valid provenance was 59/59 on final retrieval, with 32/59 relevant excerpts. The browser runs did not cover every reviewer transition, every role on every route or a complete accessibility audit. No comparable human baseline supports a productivity claim.
5. **Operational evidence.** Run hosted CI, inspect uploaded summaries, rehearse backup recovery on a separate host and test upgrades from the older pgvector stack. The full 20-rule persisted worker workload at 100,000 invoices, sustained edge load and recovery objectives remain unmeasured.

## Executed checks

Commands are shown from the project root with local Python paths shortened. See [full reproduction steps](README.md) for environment settings and [deployment](../operations/DEPLOYMENT.md) for private configuration. Docker commands used separate review project names and fresh volumes. The local clone had the working-tree changes applied before the build. Nothing was committed.

| Command or command group | Actual result |
|---|---|
| `git status --short -uall`, `git diff HEAD`, `git ls-files --others --exclude-standard`, `git diff --check` | Reviewed tracked diffs and new files, configuration, test evidence, links, image dimensions and source/bundle signatures. |
| `ruff check backend tests data_generation ml rag infra scripts` and `ruff format --check` on the same directories | Passed, 188 formatted Python files. |
| `python -m mypy`, `npm run lint`, `npm run build` | Passed, 79 mypy source files. Build runs TypeScript without emitting and creates Vite production assets. |
| `python tests/local_qa.py -q --tb=short tests/backend/integration/test_reporting_security.py tests/backend/integration/test_authentication.py` | 22 passed, one warning. Included in the full run. |
| `python tests/local_qa.py -q -ra --tb=short --junitxml=reports/generated/release-pytest.xml` | 995 passed in 64.38 seconds. Two warnings, TestClient deprecation and Isolation Forest sample size. |
| `npm run test --workspace frontend -- --reporter=json --outputFile=reports/generated/release-vitest.json` | 80 passed. |
| `PLAYWRIGHT_CHANNEL=chrome ./node_modules/.bin/playwright test --reporter=line` | 18 fixture cases passed in 42.1 seconds. |
| `QA_RESTORE_REPORT=reports/generated/release-restore.json PLAYWRIGHT_CHANNEL=chrome python tests/local_qa.py live` | Five live cases passed in 18.5 seconds. Native restoration reconciled 120 invoices, USD 290,981.7100, ten documents, 20 chunks, three exceptions and four roles. |
| `python -m pytest -q -m 'not integration'` | Separate CI-style subset passed 943, skipped two opt-in cases and deselected 50 integration cases. The complete suite executed them. |
| `python tests/local_qa.py benchmark reports/generated/review-scale.json --transactions 100000` and the default run with `review-small.json` | Both sizes passed source reconciliation and sampling checks. |
| `/usr/bin/time -l python -m app.modules.risk.controls.evaluate reports/generated/release-source --output reports/generated/review-peak.json` | Initial resource collection failed on a restricted system call. Authorized rerun measured wall time and RSS. All rule counts and exposure agreed with the earlier run. |
| `uv export --offline --locked --all-extras --no-emit-project --format requirements-txt`, `pip-audit --require-hashes --disable-pip` on that export, `npm audit --json` | No known advisories returned for 77 Python packages and 373 npm dependencies in the respective reports. |
| `bandit -r backend/app ml rag data_generation -f json` | Exit 1, nine low findings, no medium or high findings. |
| `docker compose config --quiet`, `up --build --wait`, `--profile test run --rm --build database-tests`, synthetic seeds and `python3 infra/smoke.py --invoice-count 120` | PostgreSQL 17.12 and pgvector 1.0.0 reached 0015. All 50 repeated database tests passed in 27.93 seconds, one warning. Reconciled a second database through `pg_dump` and `pg_restore`. Passed smoke checks after restart. |
| `docker compose -f compose.production.yml --profile bundled-db build db backend frontend`, `run --rm migrate`, `up -d --wait`, `nginx -t` and HTTP probes | Local production configuration passed. Readiness returned success, schema route 404, anonymous identity 401, untrusted preflight 405 without an origin grant. |
| `node_modules/.bin/playwright test -c tests/live` against a fresh Compose stack | Five repeated cases passed in 18.8 seconds with the dedicated missing-order seed and offline policy corpus. |
| `gitleaks git`, `gitleaks dir`, `docker image save`, `trivy image --offline-scan --scanners vuln --input …` | Eight historical alerts verified as false positives. Seven source hash alerts on the working files. Image findings remain open. The intermediate digest formatting error and unavailable nginx 1.30.7 tag were resolved before the final builds. |
| `python scripts/collect_metrics.py --collect reports/generated` and `python scripts/collect_metrics.py` | Rebuilt and validated the [ledger](../../PROJECT_METRICS.md) from retained inputs. Timings and totals include no unverified uplift. |

**Distinct suite total — 1,098 executed and passed, zero failed or skipped in the full suites.** Parameterized cases count individually. Repeated and focused runs do not inflate this count. Test results do not override the security and functional gates.

## Files reviewed

The working tree contained 52 modified tracked files and 26 additions relative to the base commit. This inventory includes the implementation already present at review start. It excludes ignored logs, temporary databases, generated source records and build caches.

### Modified

- **.github** — `.github/workflows/ci.yml`
- **Root** — `COMPLIANCE_COPILOT.md`, `DECISIONS.md`, `DEPLOYMENT.md`, `KPI_DICTIONARY.md`, `ML_MODEL_EVALUATION.md`, `MODEL_CARD.md`, `OPERATIONS.md`, `PERFORMANCE_REPORT.md`, `PROJECT_METRICS.md`, `PROJECT_PLAN.md`, `RAG_EVALUATION.md`, `README.md`, `RISK_CONTROL_MATRIX.md`, `RISK_METHODOLOGY.md`, `SECURITY.md`, `SECURITY_REVIEW.md`, `TEST_REPORT.md`, `compose.production.yml`, `docker-compose.yml`
- **backend** — `backend/Dockerfile`, `backend/app/modules/identity/permissions.py`, `backend/app/modules/reporting/api.py`, `backend/app/modules/reporting/executive.py`, `backend/app/modules/risk/controls/engine.py`, `backend/app/modules/risk/controls/registry.py`
- **docs** — `docs/control-catalog.md`, `docs/controls.md`
- **frontend** — `frontend/Dockerfile`, `frontend/src/features/anomaly-actions.tsx`, `frontend/src/features/anomaly-detail.tsx`, `frontend/src/features/copilot.tsx`, `frontend/src/features/dashboard/executive.tsx`, `frontend/src/lib/copilot.ts`, `frontend/src/lib/data.ts`
- **ml** — `ml/data.py`, `ml/features.py`, `ml/metrics.py`, `ml/pipeline.py`
- **rag** — `rag/answers.py`
- **tests** — `tests/backend/integration/test_authentication.py`, `tests/backend/integration/test_reporting_security.py`, `tests/backend/unit/test_executive_reporting.py`, `tests/benchmark.py`, `tests/controls/test_rules.py`, `tests/frontend/copilot.test.ts`, `tests/frontend/shell.test.tsx`, `tests/live/transactions.spec.mjs`, `tests/live_qa.py`, `tests/ml/test_features.py`, `tests/ml/test_pipeline.py`, `tests/rag/test_copilot_pipeline.py`

### Added

- **Root** — `.gitleaksignore`, `CONSULTING_CASE_STUDY.md`, `CV_BULLETS.md`, `DEMO_SCRIPT.md`, `INTERVIEW_PREPARATION.md`, `RELEASE_READINESS.md`, `REVIEW_REPORT.md`
- **docs** — `docs/metrics-history.md`, `docs/release/README.md`, `docs/release/container-review.json`, `docs/release/evidence.json`, `docs/release/inventory.md`, `docs/release/scale.json`, `docs/release/small.json`, `docs/screenshots/control-evidence.png`, `docs/screenshots/executive.png`, `docs/screenshots/policy.png`, `docs/screenshots/transactions.png`
- **frontend** — `frontend/src/features/anomaly-evidence.tsx`
- **infra** — `infra/nginx/nginx.conf`, `infra/nginx/start.sh`, `infra/postgres/Dockerfile`
- **scripts** — `scripts/collect_metrics.py`
- **tests** — `tests/backend/unit/test_release_metrics.py`, `tests/frontend/anomaly-actions.test.tsx`, `tests/frontend/anomaly-evidence.test.tsx`
