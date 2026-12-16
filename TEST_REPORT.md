# RiskLens AI test report

## Results on 17 December 2026

**1,069 passed, 0 failed, 0 skipped** in the final runs. The total counts executed test cases once, including distinct parameter inputs. It excludes retries, benchmark calls, build steps and static checks. Python had 335 distinct test functions before parameter expansion. This extends an existing suite. It does not represent 1,069 newly written tests.

| Runner | Passed / run | Duration | Scope |
| --- | ---: | ---: | --- |
| Pytest 9.1.1 | 974 / 974 | 45.44 s | Includes 47 PostgreSQL integration cases, scale tests and optional ML candidates |
| Vitest 5.1.2 | 74 / 74 | 3.21 s | 9 frontend test files |
| Playwright 1.66.0, Chrome | 18 / 18 | 45.9 s | Isolated API fixtures, one worker |
| Playwright 1.66.0, Chrome | 3 / 3 | 15.3 s | Compiled frontend, loopback Uvicorn and PostgreSQL, one worker |

[Redacted results and source hashes](docs/qa-results.json) · [Security review](SECURITY_REVIEW.md) · [Measured timings](PERFORMANCE_REPORT.md)

Ruff lint and formatting passed on 183 Python files. Strict mypy passed on 78 application source files with optional imports available. Frontend lint and the production build succeeded. The two Pytest warnings concern Starlette’s deprecated httpx TestClient integration and Isolation Forest reducing max_samples from 256 to the fixture size of 60. Neither was filtered. The fixture browser run emitted a terminal color configuration warning. Bandit exited 1 with nine low findings, recorded separately from functional test results.

## Coverage and interpretation

| Area | Python cases | Checks |
| --- | ---: | --- |
| Backend | 195 | 113 API, 47 integration, 22 unit and 13 reporting. Migrations, actual grants, FKs, snapshot immutability, rollback, session rotation and replay, role changes, API limits, department and record access, exact amounts, report parsing and audit commits |
| Security | 183 | Route registration, role allowlist, attacks on identity boundaries, administrator protections, headers, masking and policy checks. Many are parameterized route contracts. |
| Controls | 110 | Positive, negative, boundary and order/repeat checks across RC-001 through RC-020, missing evidence, matched obligations, grouped payments and non-additive exposure |
| Risk | 109 | All 25 heatmap coordinates, ordinal severity, appetite overrides, reassessment, Decimal estimates and independent decisions |
| Data quality | 94 | Rule success and rejection, malformed uploads and archive safety, duplicate normalization, reference coverage, scoring, review and 10,000-row pipeline |
| RAG | 84 | Role and document access, lexical retrieval, altered or duplicate citations, offline uncertainty, prompt screening, source integrity and evaluation accounting |
| Audit and remediation | 74 | Finding transitions, separation of duties, overdue boundaries, evidence and independent verification. The database workflow test is counted under backend. |
| Model governance | 64 | Approval independence, evidence, version and policy boundaries |
| Synthetic generation | 29 | Determinism, structural integrity, anomaly scenarios, financial values, label isolation and a 100,000-invoice controlled-name export |
| ML | 28 | Future and same-day leakage, grouped splits, label maturation, feature exclusions, train-only preprocessing, inference restrictions, artifact tampering, candidate training and SHAP |
| Environment and schema | 4 | Configuration helpers and source inventory compared with migration definitions |

### What the new checks established

- The full control queue ran on 160 generated invoices in an isolated migrated database. All 20 published processed counts, exception counts, unevaluated counts and result-key sets agreed with the source snapshot. This checks persistence parity with the same rule engine. Independent expected outcomes come from the rule fixtures, plus a separate SQL comparison for RC-003.
- Signed API requests reconciled USD 0.3003 and EUR 9.9999 separately across posted records, dashboard and PDF. Voids and another department were excluded. The CSV intentionally includes visible void records, so reconciliation filters by status. The workbook tests opened all eight export projections and checked ZIP integrity, grain, shape and formula absence. Some projections used an empty population. The 5,000- and 100,000-invoice runs reconciled posted value to the dashboard and PDF.
- Signed HTTP checks assert the actual database and the runtime role `risklens_app`. Elevated access handles setup and independent inspection. Authorization checks include denied report release without a broken dataset FK, unassigned audit access, sibling tasks, cross-department payments, organization-wide control evidence, conversation ownership and revoked sources. Real workflow services exercised evidence, rejections, independent task verification and finding closure.
- The live browser loaded all 16 admin destinations against a newly migrated database. A second journey signed in, changed transaction pages, searched for a stored invoice, inspected evidence, refreshed the session, downloaded the 120-record CSV and signed out. A third journey submitted RC-003, refreshed history, inspected the completed job and verified the three stored exceptions and missing-order evidence. Fixture tests cover additional roles, navigation at 1440 and 390 pixels, drawer behavior at 320, 390 and 768 pixels, a desktop accessibility check, input validation, export denial and revocation. Vitest covers citation structure, unsupported answers and retrying an unavailable search with reserved characters while keeping stale rows hidden.

## Failures that informed changes

The initial Python environment ran 913 cases and skipped 37. The first integration attempt had 30 passes and three failures involving an incomplete ready-data fixture, missing ORM index declarations and an obsolete revision expectation. Those were fixed and the migration path rerun. The first benchmark also uncovered an HTTP 500 from a PostgreSQL grouping error. A PDF assertion split a currency and amount at a line break, so extraction now normalizes whitespace while preserving exact number assertions.

Subsequent runs included a 959-pass run with a failure from inherited migration credentials and a 964-pass run with a failure because a development guard test still required an attack to pass. The former now constructs an explicitly credential-free migration environment. The latter requires blocking and separately checks that a simulated guard miss scores zero. Original benchmark questions and past results remain unchanged. Earlier mypy runs also exposed missing optional packages and XML event typing issues. The final suite ran after fixes and additional regression tests.

A follow-up run exposed five regressions. Department attribution conflicted between model inventory and exports, a hidden dataset returned a successful dashboard response, private control anomalies changed a viewer’s response, and two searches expanded wildcard characters. All five reproduced before fixes and passed with the changes. A later full suite recorded 973 passes and one failed assertion that expected an unescaped search parameter. The updated assertion verifies both bound values and both SQL escape clauses. The new frontend test first failed during session cleanup because its logout fixture was installed too late. That setup was corrected and the suite rerun.

## Reproduction

Run from the repository root with a non-root Python 3.12 environment, Node 26, npm, uv, Chrome and a compatible pgserver wheel. The measured host is described in [PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md). The local harness uses pgserver only for disposable verification. It creates a private temporary directory, starts PostgreSQL on a Unix socket with TCP disabled, generates temporary credentials, initializes the roles and extension, migrates to head and cleans up at exit. Local trust authentication is confined to that private socket. Do not use it for a shared database.

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python '.[dev,data,ml]' pgserver==0.1.4
npm ci
npm run lint
npm test
npm run build
PLAYWRIGHT_CHANNEL=chrome ./node_modules/.bin/playwright test --reporter=line
.venv/bin/python tests/local_qa.py -q -ra --tb=short --junitxml=reports/generated/qa.xml
PLAYWRIGHT_CHANNEL=chrome .venv/bin/python tests/local_qa.py live
.venv/bin/python tests/local_qa.py benchmark reports/generated/qa-benchmark.json
.venv/bin/python tests/local_qa.py benchmark reports/generated/qa-scale.json --transactions 100000
.venv/bin/ruff check backend tests data_generation ml rag
.venv/bin/ruff format --check backend tests data_generation ml rag
```

Use a fresh output filename for the benchmark. On the measured host the existing backend virtual environment was preserved. Equivalent isolated tool and scientific layers were installed with the following commands. The library path supplies the wheel's OpenMP runtime on this Mac.

```sh
uv pip install --target /private/tmp/risklens-qa-tools pgserver==0.1.4 Faker==37.12.0
uv pip install --target /private/tmp/risklens-qa-ml numpy==2.2.6 scikit-learn==1.7.2 xgboost==3.0.5 shap==0.49.1 scipy==1.15.3 joblib==1.5.2 pandas==3.1.1
uv pip install --target /private/tmp/risklens-qa-types --no-deps mlflow-skinny==3.5.1
PYTHONPATH=/private/tmp/risklens-qa-ml:/private/tmp/risklens-qa-types .venv/bin/python -m mypy
export PYTHONPATH=/private/tmp/risklens-qa-tools:/private/tmp/risklens-qa-ml
export DYLD_LIBRARY_PATH=/private/tmp/risklens-qa-ml/sklearn/.dylibs
```

The environment exports apply to the local_qa.py commands above when using isolated layers. MLflow was available for type discovery only. PostgreSQL 17 with pgvector 0.8.1 in Compose, concurrent multi-client behavior, other browser engines, remote model generation, production identity infrastructure and full live write journeys for every role remain unverified. No line-coverage percentage or formal accessibility conformance is claimed.
