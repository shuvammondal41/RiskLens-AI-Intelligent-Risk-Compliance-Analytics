# RiskLens AI final audit

**20 December 2026 IST · Hold production.** The application is suitable for isolated synthetic demonstrations. The latest images have one critical and 130 high package findings. Phase 6 remains open.

## Change since the preceding audit

| Measure | Earlier | Verified rerun |
|---|---:|---:|
| Critical / high image findings | 1 / 123 | 1 / 130 |
| Controls with evaluable records | 18 / 20 | 20 / 20 |
| Persisted rules compared to SQL at 100,000 invoices | 1 | 20 |
| RC-006 recipe recall | 50.00% | 100.00% |
| RC-007 recipe precision / recall | 46.76% / 87.82% | 76.75% / 87.82% |
| Micro precision / recall across 16 recipe mappings | 93.14% / 92.58% | 97.13% / 97.93% |
| XGBoost precision / recall / F1 | 86.31% / 47.29% / 0.6110 | 84.71% / 55.42% / 0.6700 |
| Macro precision / recall at six retrieval slots | 24.00% / 82.67% | 26.00% / 86.00% |
| Relevant, authorized excerpts | 32 / 59 | 36 / 52 |
| Implemented risk indicators | 3 dashboard rates | 15 period indicators plus prior diagnostics |
| Passing automated cases | 1,109 | 1,126 |

[Prior measurements](docs/release/prior-summary.json) · [Prior images](docs/release/final-security.json) · [Current ledger](PROJECT_METRICS.md) · [Current images](docs/release/verified-security.json)

The December 18 scale, frontend and model runs and the December 20 IST Python and container rechecks use synthetic records. The updated generator changes the data and some split membership. The comparison cannot isolate causality. Timing measurements are local observations.

## Scope and plan reconciliation

Reviewed the local working tree based on `7784f2a`, including changes outside that commit. The [plan](PROJECT_PLAN.md) defines **seven phases, 0–6**. There is no authoritative numbered list of 20 development steps. The following 20 review areas are an audit crosswalk to the plan and [requirements](REQUIREMENTS.md). The twenty control rules are a separate population. A local pass applies only to the stated evidence. It does not sign off an entire phase.

| Area | Phase and criteria | Assessment | Evidence and outstanding work |
|---:|---|---|---|
| 1. Architecture and plan | 0 · NF01 | Reviewed | Modular application, control catalogue, risk matrix, API and data boundaries. Early phase records are historical. Align original control and KRI identifiers with the implemented registry. |
| 2. Reproducible stack | 1 · NF11 | Partial | Compiled React and FastAPI, Compose builds, health and migrations passed locally. Hosted CI and rollout remain open. |
| 3. Authentication | 2 · FR01 | Local pass | Login, session refresh, revocation, logout, disabled users and negative authentication cases. Test throttling behind the target proxy. |
| 4. Authorization and traceability | 2–6 · FR02/16/17 | Corrected and retested | Four roles, 108 explicitly protected method/path pairs including own identity. Append-only and scope tests plus task grant repair. Every object/role combination was not replayed. |
| 5. Database and migrations | 2 · NF10 | Local pass | 64 ORM tables, head 0017, integrity and rollback guards, runtime permissions and same-cluster logical restore. Cross-host recovery remains open. |
| 6. Synthetic population | 2 · FR03/NF04 | Local pass | Seed 20261216, 500 vendor records, 499 represented on posted invoices, 10 departments. Operational and label checksums verified independently. |
| 7. Quality and lineage | 2 · FR04 | Local pass | Generator validation reported zero errors on the controlled population. Separately exercised malformed files, rejected records, provenance, CSV upload and validation history. |
| 8. Transaction monitoring | 3 · FR05/NF06  | Local pass | The client requests filtered totals and a server page using envelope=true. List-only consumers remain supported. Tests cover equal dates, escaped wildcards, cross-department exclusion and empty late pages. |
| 9. Internal controls | 3 · FR06/18  | Local pass | All 20 version 5 rules published at 100,000 invoices. SQL target reconciliation and the hand-built reference ledger passed. Production policy validation remains open. |
| 10. Dashboard and KRIs | 3 · FR07/08  | Local pass | K01–K15 calculated from scoped sources. Three existing run diagnostics retained separately. The illustrative goods policy assumes no exemptions. |
| 11. Enterprise risk | 3 · investigations | Corrected and retested | Policy-backed creation, edits, evidence, control mapping, versioned assessment, mitigation and heatmap. The live setup provisions the policy by API. |
| 12. Audit findings | 3 · FR09/17 | Corrected and retested | Activation, assignment, evidence, response, submission and separate approval exercised in Chrome. Author self-approval returned 403. |
| 13. Remediation | 3 · FR09/18 | Corrected and retested | Owner assignment, due date, proof at completion, independent verification, fresh validation evidence and closure. Overdue and invalid-state rules also have automated coverage. |
| 14. Anomaly detection | 4 · FR10  | Research only | Four candidates evaluated. XGBoost gained recall at a precision cost. Payment-event blind spots remain. |
| 15. Governance | 4 · FR11 | Partial | Model cards, approval policy, drift, evaluation evidence, reviewer isolation and stale revision handling tested. The research models have no production approval. |
| 16. Document access | 5 · FR12 | Local pass | Policy upload, offline indexing, published metadata, authorized access changes and original excerpts. File isolation requires deployment review. |
| 17. Copilot and RAG | 5 · FR12–14/NF09  | Partial | Local semantic concepts, lexical ranking, source access, citations, abstention and attack fixtures verified. External generation and learned embedding performance unmeasured. |
| 18. Client reporting | 6 · FR15/NF12  | Local pass | PDF and eight spreadsheet datasets retained. Added Markdown and CSV jobs with owner, digest, source and role checks. Interrupted pending jobs require replay. No native Power BI file. |
| 19. Browser and test assurance | 6 · NF02/05/06 | Partial | All 16 navigation destinations opened against the API. Component and fixture tests supplement live journeys. The complete control-by-role matrix and accessibility certification remain unverified. |
| 20. Security, performance and operations | 6 · NF03/07/08/10/11  | Blocked | Local performance targets met under the stated test conditions. Production images still have critical and high findings. External release checks outstanding. |

## Execution evidence

| Suite | Passed / executed | Boundary |
|---|---:|---|
| Pytest | 1,013 / 1,013 | 91.53 s. PostgreSQL/pgvector, migration, scale, ML and integration options enabled |
| Vitest | 83 / 83 | Components, validation, authorization and API behavior |
| Chrome fixture | 18 / 18 | 44.9 s including mobile layouts, access and error flows |
| Chrome live | 12 / 12 | 44.4 s using a compiled client, real API, database and worker |

Counts include parameterized cases and exclude repeat runs. There were no skips or failures in the four retained reports. Pytest warned about Starlette TestClient deprecation and an Isolation Forest sample size on a small fixture. Ruff checked formatting for 197 files. Strict mypy reported no issues in 82 sources with a warning about unused per-module settings in the cold run. Frontend lint, TypeScript and Vite production build passed. See [tests and failure history](TEST_REPORT.md).

### Browser coverage

The [inventory](docs/release/inventory.md) is generated from source and the executable app. The 107 business operations exclude session and probe routes. The 113 total OpenAPI operations include them. Route and permission inventory is distinct from exercising each input, role and error response over HTTP.

| Page | What was exercised |
|---|---|
| Executive Dashboard | Reporting window, department selection, transaction count, coverage and missing-order indicators after a worker run |
| Transactions | Filtered total, next and previous pages, draft, posted and void statuses, clearing filters, stored invoice lookup, purchase order, approvals, payments and risk evidence |
| Anomaly Detection | Live navigation and unavailable state. Component tests exercised approved model selection, score requests, aligned explanations and flagged-only human review with prior decision ID. |
| Internal Controls | Catalogue and matrix, department RC-001, RC-003 queue, refresh, execution results, three persisted exceptions and evidence |
| Data Quality | CSV upload, validation date and run, history, rejected records, exception evidence, score and lineage |
| Risk Register | Policy, category, creation, editing, search, status, clear, note, map control, invalid and valid assessment, mitigation |
| Risk Heatmap | 25 cells and populated likelihood 3, impact 4 detail matched the created assessment |
| Audit Management | Create, assign, activate, finding, file upload and byte comparison, signed response, review denial and approval, close and complete |
| Remediation | Assigned action, 100% progress blocked without proof, submission, verification and completion |
| Compliance Copilot | Offline question, citation expansion, insufficient evidence, document choices, draft clearing, consent reset and reopening history |
| Documents | Upload, filter, index, role access update and reopen published record |
| AI Governance | Live navigation. Approval component required evaluation and drift references and surfaced stale revision rejection. No approved artifact was provisioned for a complete live model journey. |
| Reports | PDF and queued Markdown from the completed engagement and all 16 dataset/format combinations. Checked browser file names and signatures or headers. Separate backend tests parse files, verify totals, formula handling and denial. |
| Users | Account creation, role, department, filtering, deactivation and denied viewer access |
| Audit Logs | Event access, filtering and restricted viewer route |
| Settings | Theme and sidebar persistence, mobile restricted routes |

Sign-in, expiry/refresh, revocation, sign-out and status handling also have coverage. Fixture viewports included 320, 390, 768 and 1,440 pixels. Live tests used an administrator across all workspace destinations, plus auditors, an analyst and a viewer in specific workflows. **Exhaustive coverage of every button and state is unverified.** Remaining examples include all alternate return, cancellation and reassignment paths, every pagination boundary, full model promotion through scoring, multiple browser engines and assistive technology. A disabled action or absent data was never counted as a successful mutation.

## Financial and control assurance

Generator 1.1.0 created 1,125,368 operational rows. The source, committed database, dashboard and parsed PDF reconciled to 100,000 posted invoices and USD 3,368,588,825.8500. No exchange-rate assumptions were needed. Tests cover multiple currencies and a repeated violation across targets. The aggregate counted 7,881 distinct invoice or claim IDs with USD 71,669,480.2400 of positive gross value. Vendor flags can include many invoices. This explains why the obligation count can exceed the exception count. That gross value is an investigation population. No loss or savings estimate follows.

All 20 persisted rules ran in 268.602 seconds including the separate RC-003 worker and the queue and serial executions of 19 others. The worker time excludes subsequent SQL validation. The offline evaluator used 43.28 seconds wall time and 1,680,146,432 bytes peak resident memory. Read [performance scope](PERFORMANCE_REPORT.md) before comparing environments.

The [independent SQL queries](tests/control_reference.py) matched all 7,175 rule-target pairs with no extra or missing IDs. Each query was checked against [explicit expected IDs on a hand-built ledger](tests/backend/integration/test_reference_ledger.py) and an unrelated dataset. This provides a second implementation on the fixed synthetic calendar with one decision per target. It cannot establish real-world accuracy, an independent human review or precision on arbitrary enterprise histories. Production code handles superseding decisions separately. Evaluation of the 16 recipe-covered rules compares projected invoice IDs and recorded 5,713 hits, 169 provisional extras and 121 misses.

- **RC-006** previously missed 312 header-only discrepancies. Version 5 checks invoice net against the sum of billed quantities times prices in addition to order and receipt checks. All 624 reference IDs were detected. Another 312 invoices lacked PO evidence and remain unevaluated. Labels were unchanged in purpose. [Original diagnostic](docs/release/rc006-reference.json)
- **RC-007** verifies payment signoff and activity at the time of signed payment and invoice decisions. RC-019 retains the missing or late invoice authorization test. This avoids counting the same missing signoff under two controls. RC-007 recorded 274 hits, 83 extras and 38 misses against the recipe mapping. Investigate those differences before adoption.
- **RC-013** compared authorized synthetic employee and vendor tokens, flagging one of 499 represented vendors. Evidence omits account tokens. **RC-020** found 125 inactive-identity events among 298,167 activities using 1,002 effective-dated records. Missing history is unknown. Neither rule received an invented recipe score.
- The new [indicator catalogue](KPI_DICTIONARY.md) distinguishes reporting-period events from completed-control diagnostics. Net unpaid and excess amounts are separate from gross flagged invoices. A hand-calculated ledger checks every formula, including partial settlement and historical dates. Transaction counts use the same scoped filters as the page.

## ML and retrieval

XGBoost captured 266 of 480 synthetic positives with 48 additional alerts. It missed 214. The 10,030-invoice mature holdout is one row smaller than the earlier one. Weights and threshold were selected from training and validation only, before scoring the holdout. A [validation-only replay](docs/release/validation-ablation.json) at the original F1 policy found 0/28 missing-receipt cases with 17 features and 28/28 with 22. Both versions missed the 35 weekend and 35 after-hours payment examples in validation. Invoice-time scoring cannot observe later payment execution. Keep those deterministic checks. No promotion or savings claim is warranted. See [model evaluation](ML_MODEL_EVALUATION.md).

Local retrieval uses an explicit domain vocabulary with sparse concept similarity and lexical evidence. It can match a zero-common-word paraphrase through the authorized HTTP path. It has no verified neural embedding benchmark. The [initial hybrid run](docs/release/initial-hybrid.json) achieved 28% precision@6 and 90% recall@6 but failed one unsupported question, returning generic passages. Requiring better conceptual coverage for weak literal matches restored strict abstention from 2/3 to 3/3. Because this change followed inspection, report the v1 figures as regression evidence. Use a fresh sealed set for independent estimates.

The final rerun produced 52/52 exact provenance checks, 36/52 relevant excerpts, 2/2 access denials, zero unauthorized retrieved chunks and 2/2 blocked input attacks. The benchmark uses 13 documents, 23 chunks and 32 questions including 25 retrieval-eligible cases. No authorized provider configuration was available. Generated answer correctness, groundedness, citation completeness, entailment and generation-dependent abstention remain **not measured**. Offline excerpts cannot substantiate an AI-generated conclusion.

## Security and deployment

| Runtime | Critical | High | Disposition |
|---|---:|---:|---|
| PostgreSQL / pgvector | 1 | 73 | libxml2 CVE-2026-6653 remains at the signed candidate. No scanner fix listed. |
| API | 0 | 51 | No fixed versions listed for high rows. |
| Nginx | 0 | 6 | BusyBox and two sibling packages have fixes listed at r33 and r35. The signed repository offered r32. |

Refreshed Python 3.12 and Node 24 image pins, widened Debian package updates, rebuilt all production images and rescanned exported archives with Trivy 0.69.3. Counts are package occurrences. Three new frontend rows and four subsequent SQLite rows explain the net increase. No vulnerability exceptions were added. npm and pip advisory checks returned zero. Bandit exited 1 with four medium and nine low observations. The medium alerts involve constant SQL fragments with bound user values. [Scanner details and residual risk](SECURITY_REVIEW.md)

The production Compose configuration validated and started privately with non-root images, migrations at 0017, readiness, health, anonymous access denial and a running controls worker. The test stack and synthetic volume were removed. A local logical restore reconciled 120 invoices, USD 290,981.7100, 11 documents, 21 chunks, four roles and three exceptions. No external deployment, paid services or public endpoint were created.

## Release conditions

1. Remediate and rescan critical and high packages. Verify image identities and obtain security review of residual exposure.
2. Confirm procurement exemptions, authoritative identity histories and exception adjudication on approved data. Validate reporting retention, job recovery after interruption and upgrade rollback procedures.
3. Use new independent model and retrieval cohorts. Require explicit provider authorization and bound answer reviews before publishing generation metrics.
4. Verify hosted CI, HTTPS and proxy behavior, sustained load, cross-host restore, accessibility and role acceptance in the target environment.

[Reproduction](docs/release/README.md) · [Release decision](RELEASE_READINESS.md) · [Project plan](PROJECT_PLAN.md). Acceptance remains withheld.
