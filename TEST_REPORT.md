# RiskLens AI test report

**Verification completed 20 December 2026 IST.** 1,126/1,126 passed across the four retained reports. No skips. Counts include parameterized cases and exclude repeated runs. The Python suite was refreshed on December 20 after the December 18 frontend and scale checks.

| Suite | Executed | Passed | Evidence boundary |
|---|---:|---:|---|
| Pytest | 1,013 | 1,013 | 91.53 seconds. Database, migration, generator, quality scale and optional ML dependencies enabled. |
| Vitest | 83 | 83 | Component, shell, validation, permission, rendering and API-contract tests. |
| Playwright with fixtures | 18 | 18 | 44.9 seconds. Chrome, one worker, isolated HTTP responses. |
| Playwright with real services | 12 | 12 | 44.4 seconds. Chrome, compiled app, local Uvicorn, PostgreSQL and worker. |

[Aggregates and report digests](docs/release/evidence.json) · [Reproduction commands](docs/release/README.md) · [Route inventory](docs/release/inventory.md)

## What was tested

- **Database and authentication** — Alembic head 0017, clean upgrade, schema parity, rollback checks, relationship constraints, database reader permissions, session renewal and revocation, route grants, department scope and object restrictions.
- **Controls and finance** — pass/fail and missing evidence paths, all-rule worker publication on 160 seeded invoices, parameter validation, SQL ID parity for all 20 rules in the scale benchmark, repeated obligations, void and out-of-window linked invoices, corrupt references, mixed department and currency handling. The larger benchmark reconciled header totals to the dashboard and the parsed PDF.
- **Data quality and risk** — malformed input, uploads, validation exceptions and lineage, scale gates, scoring arithmetic, stale assessment rejection and permission checks. The sample validator returned 17 errors on seven records, six rejected, score 86.62. A rule score is different from the proportion of accepted rows.
- **ML and governance** — null relationship joins, temporal features, unavailable payment and approval events, split purging, invalid metrics, inference, artifact checks, SHAP, reviewer independence, approval freshness and drift.
- **RAG** — authorization, question and source injection guards, insufficient evidence, provider failures with mocked transports, quotation identity, forged labels, uncited numbers and contradictory interpretations. A real local offline query also ran through the browser.
- **Audit and reporting** — evidence and state transitions, management roles, independent task verification, export authorization, CSV formula handling, workbook structure, PDF content and financial totals.
- **Frontend** — route navigation, role-restricted paths, form validation, refresh and sign-out, pagination, filtering, drawer inspection, control queue to evidence, server-derived indicators, contributions aligned to invoice IDs, paginated model selection, rejection of validation-only scores, cited policy retrieval and abstention. Fixture checks include 320, 390, 768 and 1,440 pixel layouts. The live navigation sweep used an administrator. The live policy query used an auditor.
- **Recovery** — an isolated logical dump restored into a second database with the same cluster roles. Compared 120 invoices, USD 290,981.7100, 11 published documents, 21 chunks, four roles, three exceptions and revision 0017.

## Current verification and corrected failures

- Recorded control tests include a 20-query hand-built PostgreSQL reference ledger with an unrelated dataset denial. Corrected the expected RC-003 set to include the pre-existing fixture invoice without a PO. The separate 100,000-invoice run is benchmark evidence, outside the Pytest count.
- A first ML experiment using prior invoice references failed identifier invariance. The replacement uses prior same-vendor amounts. The finalized feature suite preserves the original invariance test. The retrieval regression that previously asserted a known omission now verifies the repaired source hit and proves an intentionally omitted source still scores zero.
- A reporting fixture was rejected by the ready-manifest constraint. Added the required record count. The hand ledger exercises all 15 formulas and cutoff boundaries. Snapshot tests cover access scope, stale data, reuse of a request key, CSV and Markdown. Chrome covered filtered counts, the indicator panel, invalid currency and the authorized Markdown download.
- The first local reference-query benchmark hit a timeout. The disposable owner now analyzes newly loaded data. Only the QA comparison uses a 60-second local ceiling. Production query limits remain unchanged. A missing source-event index was corrected and retested.
- Python checks emitted a TestClient deprecation warning and a small Isolation Forest sample warning. The first incremental mypy process stalled against evicted cache files and was terminated. A cold check passed with an unused configuration warning and a second run using a fresh temporary cache passed on 82 sources. Ruff lint and formatting passed, as did ESLint, TypeScript and Vite. The separate Bandit and Trivy findings remain open.

## Earlier audit regressions

[Final audit](docs/release/FINAL_AUDIT_REPORT.md) covers the added permission regression, seven live cases and three component tests. The live cases include the author, owner and reviewer handoffs, a deliberately rejected self-approval, evidence uploads and downloads, risk mapping, a rejected unsupported assessment, administration, a CSV validation, policy access, mobile denials and all eight report datasets in both formats. Component tests use isolated responses for stale model approvals, prior anomaly decisions and evidence pagination.

Earlier attempts failed at selectors for nested labels, the conflicting task permission, missing assessment prerequisites and a download burst. The eleventh response was HTTP 200 without a Chrome download event. Pacing individual clicks by 200 ms retained all sixteen file assertions. No authentication quota was disabled. Only the latest full run for each suite contributes to the total.

## Earlier review runs and fixes

The dashboard regression checks include missing chart counts, unavailable exposure without control coverage, version replacement, legacy history, paginated searches and rejection of inconsistent restore and timing evidence. The first changed frontend run passed 72 of 74. It exposed a filter reset and a fixture claiming retrieved evidence without a citation. Preserved department choice across date changes, corrected the positive fixture and tested that uncited retrieval fails. The first new live run passed four of five. Repeated administrator logins hit the per-account/IP quota after the smoke test. The policy journey now uses the intended auditor identity. The quota remains enabled. A screenshot exposed an unserved SVG in the local harness. Static serving and image checks now cover it.

Strict mypy initially found three typing errors in the dashboard queries. The final run passed on 79 source files. Ruff check and format passed on 188 files. ESLint, TypeScript and Vite production build passed. The full Python suite emitted a Starlette TestClient deprecation warning and a small-fixture Isolation Forest sample-size warning.

A separate CI-style run using `-m 'not integration'` passed 943 cases with two opt-in skips, 50 deselections and three warnings. These cases were included in the full run. A clean source export repeated all five live cases after fresh locked installation. The earlier release snapshot passed the then-current 990-case Python suite in the clean environment in 71.60 seconds. One scale rerun returned HTTP 401 following a long interruption. It was discarded and both sizes were rerun from fresh clusters without weakening authentication.

No production load, paid model call, exhaustive browser state matrix, coverage percentage or accessibility certification is claimed.

## Earlier container repeat on 18 December

A local clone at `7784f2a` with the reviewed working files applied built the development and production layouts using fresh projects. PostgreSQL 17.12, pgvector 1.0.0 and Python 3.12.16 ran the 50 database integration cases again in 27.93 seconds. All passed with the TestClient warning. The first test image also warned about an unwritable cache. Moving its cache to `/tmp` resolved that warning without changing test selection.

The packaged nginx 1.30.9 UI passed the five live Chrome cases again in 18.8 seconds on a separate 120-invoice seed with a 2.5% missing-order recipe. The default seed separately passed login, detail and CSV checks before and after a database restart. A second database restored 120 posted invoices totalling USD 290,981.7100 at revision 0015. Production configuration passed local readiness, schema hiding and anonymous denial probes. [Retained evidence](docs/release/container-review.json)

These repeats contribute no additional cases to the current total. The local runs did not exercise remote Actions storage, TLS termination, image rollout or cross-host recovery.
