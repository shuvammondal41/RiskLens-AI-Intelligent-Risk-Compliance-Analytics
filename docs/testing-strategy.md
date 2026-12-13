# Planned testing and evidence strategy

No application tests existed in phase 0. Phase 1 adds backend tests (not executed due dependency access), two opt-in PostgreSQL integration tests, six passing frontend tests and an environment-generator self-check. See [actual results](verification-phase-1.md). The strategy below still describes the full future scope. The target is at least 50 meaningful passing tests, not 50 files or parametrized repetitions. A route inventory, catalog count or documentation check cannot satisfy it.

The database step adds mapper/financial-type/repository unit tests, real PostgreSQL model-integrity tests, clean upgrade/schema-parity/downgrade/re-upgrade in a generated-name disposable database, and a dependency-free source inventory check. Use the opt-in database-tests Compose profile for privileged migration testing; ordinary fixtures roll back data in an outer transaction. These new PyTest tests remain unexecuted due the environment limits in [database verification](verification-database.md). Source inventory checks do not count as passing database tests.

## Suite boundaries

| Suite / location | Tooling | Required behaviors |
| --- | --- | --- |
| tests/backend/unit/ | PyTest | Each C01–C20: normal, exception, exact threshold, eligibility and missing-source behavior; each K01–K15: hand-calculated inputs, denominator/coverage and no-data behavior; finding state machine; deterministic feature preprocessing |
| tests/backend/integration/ | PyTest + actual PostgreSQL/pgvector | Migrations/constraints, snapshot publication, staging rejections, dataset-qualified FKs, Decimal round trips, duplicate import/job recovery, optimistic concurrency, atomic audit and runtime privilege restrictions, permission-filtered vector retrieval |
| tests/backend/api/ | PyTest + FastAPI client and PostgreSQL | Pydantic/OpenAPI contract, four-role authorization and IDOR denials, token/session lifecycle, bounded filters/uploads, no secret/error leakage, idempotency, source/run reconciliation and export sanitization |
| tests/frontend/ | Vitest + React testing utilities selected in phase 1 | User-visible loading/empty/error behavior, filter state, pagination, sorting, decimal/currency display, accessibility semantics, AI draft/abstention states; network fixtures explicitly labeled |
| tests/e2e/ | Playwright | Analyst imports/selects ready snapshot, runs controls, drills into evidence, creates finding; independent auditor rejects/accepts closure; viewer cannot mutate/export; assistant cites authorized policy or abstains |
| ml/ evaluation + backend tests | PyTest, Scikit-learn metrics, MLflow | Fixed feature/split manifests, train-only transforms, no labels/future-outcome leakage, baseline/XGBoost comparison, schema/artifact rejection, promotion denial, SHAP provenance |
| rag/ evaluation + backend tests | Versioned question set + PyTest | Retrieval/citation support, missing sources, role isolation before vector selection, permission changes, injection, provider timeout/rate limit, invalid output and deterministic adapter contract |

Use deterministic tiny fixtures with expected outcomes computed independently from the implementation. At least three behavioral cases per control alone provide meaningful depth beyond the 50-test target; do not lower rule coverage to hit a round number. Avoid giant snapshots or tests that merely repeat the implementation's formula without independent expected values. Freeze clocks and ordered outputs where time or ordering matters.

## Financial correctness cases

Cover partial receipts/returns, multiple invoice lines, partial settlements, payment reversals, currency precision, exact tolerances, zero denominators, duplicate invoice numbers across vendors, prior-vs-current approval/vendor state, reporting-period boundaries and immutable source versions. Reconcile invoice totals and KRI/dashboard aggregates against independent SQL using identical scope; do not compare the API to itself. Synthetic malformed data must be rejected rather than silently coerced into valid transactions.

## ML evaluation

Freeze a holdout before fitting or selecting thresholds. Log temporal split IDs plus vendor-disjoint diagnostic results, class prevalence and seed. Exclude injected scenario names, ground-truth flags and future payment outcomes from input features. Fit imputers/encoders/scalers on training only. Report rule-only and Scikit-learn baselines alongside XGBoost; use PR-AUC, precision/recall at stated threshold, precision at declared analyst review capacity, and error slices. Report calibration only if a probability claim is intended. SHAP values explain the model, not causal financial risk.

## RAG evaluation

Before tuning prompts, author 30 distinct reviewed questions: 18 supported by approved policy sources, 6 requiring abstention, and 6 adversarial (including restricted-source requests and indirect prompt injection). Each entry records ID, role, question, expected source/chunk/version or required abstention/denial, forbidden disclosures and rubric. Keep a held-out portion frozen and disclose any tuning reuse. Stub provider outputs in CI; live provider runs are separate, explicitly enabled and budgeted.

Capture retrieval relevance, supported/unsupported citations, answer correctness, abstention errors, denied-access results, latency and token usage with provider/prompt/corpus/embedding versions. An independent reviewer checks each live answer against source text. Set rubric and quality thresholds before the first scored run and retain failures. All must-deny access cases must pass; any disclosure blocks release. Do not claim nondeterministic generation becomes deterministic merely by setting a seed.

## CI and release validation

Phase 1 introduces pinned Python/Node checks, lint/type checks, dependency/secret scanning, frontend build and a PostgreSQL/pgvector test service. Later phases add relevant suites; unit/API tests do not rely on public networks. Start isolated databases with migrations, never production credentials. Playwright artifacts and redacted reports are retained by CI; model binaries, provider keys and financial payloads are excluded.

At integration release, benchmark the 100k-invoice dataset on a declared reference machine, collect warm-up/sample sizes and failures, test full control-run coverage, inspect query plans and exercise backup/restore. Test provider-disabled mode so basic P2P/risk workflows function without a key. Report exact commands, environment, commit, outcomes and skips in the evidence ledger. No CI badge, passing-test total, coverage or performance claim may be published before that evidence exists.

## Synthetic generator verification

Run `.venv/bin/python -m pytest tests/data_generation -q`. Core tests explicitly stub display names only; real NumPy/Pandas exercise seeded workflows, Decimal amounts, all 16 observable recipes, references, labels/features, export checksums, no-overwrite and failed-load reporting. The real Faker case requires the pinned dependency. `RUN_GENERATOR_BENCHMARK=1` enables the separate 100k export case; use a fresh output directory. `RUN_GENERATOR_DB_TESTS=1` enables disposable PostgreSQL loading/count/guard/reset verification through the database-tests profile. Current results and unresolved gates: [generation verification](verification-generation.md).

## Control-engine slice

`tests/controls` has one positive, negative, boundary and repeat/order regression case per RC control, plus focused Decimal, partial receipt/return, partial invoice, scope, identity alias, exposure deduplication and evaluation error-count checks. It uses explicit hand-authored operational fixtures, not ground-truth answers passed to detection. Retained 100k CSV evaluation is a separate measured artifact; it does not replace PostgreSQL integration. API access-denial and independent-review tests and a disposable-DB queue/deduplication/Decimal/rollback test are added under tests/backend but remain unexecuted locally. See [actual control verification](verification-controls.md).

Data quality tests under tests/governance exercise every DQ rule with valid/invalid data, Decimal/date boundaries, duplicates, null/equal-dimension scores and coverage, no source mutation, role/scope and independent review. File fixtures cover CSV encoding/quoting/width/limits plus XLSX numeric/rich strings, invalid ZIP/XML, traversal, formulas, external links, DTD/entities and expansion bombs. The opt-in 10k invoice pipeline writes an exclusive measured report; its synthetic fault schedule is not a detection-accuracy evaluation. Backend API and disposable PostgreSQL tests cover identity denial, department IDOR, oversize uploads, raw-byte preservation, run fingerprinting, append-only privileges and migration 0006 rollback/reupgrade. These backend/DB tests require dependencies and PostgreSQL; no passing claim comes from source inventory. See [data quality verification](verification-data-quality.md).

ML checks in tests/ml cover strictly prior/same-day history, outcome changes, missing/future master data, Decimal/source validation, group purging, label maturation, train-only preprocessing, known tied metrics, artifact repeatability/tampering, scope/review guards and post-validation inference. Candidate fit/SHAP smoke is skipped while dependencies are absent. tests/backend/api/test_anomalies.py and integration/test_anomalies.py define denied access and disposable migration/grant gates, but no backend test executed here. Complete real worker/source/approval/review concurrency tests before accepting serving. Exact commands and results: [ML evaluation](../ML_MODEL_EVALUATION.md).

ERM tests cover every 5×5 rating cell with effectiveness endpoints, exact Decimal financial estimates, strict malformed inputs, category/appetite/severity boundaries, independent workflow decisions, owner/closed-state guards, evidence target/flag membership and chronological/stale/mixed-policy/UTC analytics. Backend tests add denied access, stale versions, exact transport types and a disposable workflow/Decimal/history/grants/downgrade/reupgrade gate. Actual results and unavailable runtime tests: [ERM verification](verification-enterprise-risk.md).

Audit tests in tests/audit exercise shared detector-to-lifecycle/file guards, all stage/role/duty boundaries, stale closure proof, progress/overdue/money and hostile/malformed files. Tests/backend adds identity/IDOR/strict-body checks and a disposable PostgreSQL canonical-invoice detection→finding→remediation→verified-closure/grants/downgrade-refusal gate. These backend tests have not executed locally. See [audit verification](verification-audit-workflow.md); an offline actor fixture is not authenticated HTTP acceptance.
