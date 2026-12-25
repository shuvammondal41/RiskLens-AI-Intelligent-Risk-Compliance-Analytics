# RiskLens AI verified project metrics

[25 December 2026 worker benchmark](docs/release/WORKER_REMEDIATION.md#final-constrained-run) · In a separate run at `874f8df`, one worker completed all 20 controls on 100,000 synthetic invoices in 652.692 seconds. Peak process RSS was 440,721,408 bytes under a 512,000,000-byte limit with 0.1 CPU and no swap. All 7,175 flags matched independent SQL. Generation, ingestion and the database ran separately.

## Historical audit

Collected 2026-12-19 UTC from synthetic records. [Aggregate evidence](docs/release/evidence.json) · [Raw timings](docs/release/scale.json) · [Inventory](docs/release/inventory.md) · [Reproduction](docs/release/README.md)

## Financial population and coverage

| Measure | Verified result |
|---|---|
| Posted invoice headers processed | 100,000 · USD 3,368,588,825.8500 |
| Vendor and department records in dataset | 500 vendors and 10 departments |
| Represented on posted invoices | 499 vendors and 10 departments |
| Implemented internal controls | 20 versioned Python rules over PostgreSQL snapshots |
| Successful executions | 20 completed offline, 20 with evaluable records. 20 successful persisted runs in 268.602 s |
| Persisted exceptions vs separate SQL queries | 7,175 matching rule-target pairs, 0 extra, 0 missed. Micro precision 100.00%, recall 100.00% |
| Control precision / recall | 97.13% / 97.93% micro across 16 recipe-referenced rules |
| Unique flagged obligations | 7,881 · USD 71,669,480.2400 gross at risk |
| Processed compliance documents | 11 published, 21 persisted chunks in restored live QA |
| Business REST operations | 107 distinct method and path pairs excluding authentication and probes, 113 OpenAPI operations overall |
| Workspace destinations / ORM tables | 16 / 64 |
| Implemented KRIs | 15 · [K01–K15](KPI_DICTIONARY.md), 1201.5 ms for one complete API request |
| Access roles | 4 · admin, analyst, auditor, viewer |
| Automated tests | 1,126 executed, 1,126 passed |
| Offline detection | 37.550 s for all rules, excluding load, snapshot preparation and evaluation |
| Offline evaluator wall time / maximum resident set | 43.28 s / 1,680,146,432 bytes |
| Persisted RC-003 worker | 11.168 s, single run |
| Transaction API median / p95 | 17.835 / 18.435 ms |
| Dashboard API median / p95 | 53.882 / 55.067 ms |
| Mixed load, 10 authenticated users | Transaction p95 79.499 ms, dashboard p95 109.608 ms · 100 measured requests, 0 failures |
| Processing efficiency improvement | Not measured. No comparable manual baseline. |

API timings use an in-process client. Timings are serial unless marked mixed load. Gross flagged obligations include invoices and expenses, deduplicated by obligation and currency. They do not establish loss or recovery. The dashboard uses a narrower set of invoice-target violations.

## Control evidence

5,713 true positives, 169 provisional false positives and 121 false negatives at the rule and invoice level. Multiple rules can refer to one invoice. Synthetic labels cover selected scenarios only. Exception counts below retain each rule's native unit.

| Rule | Population | Unevaluated | Exceptions | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| RC-001 Duplicate invoice detection | 100,000 | 0 | 624 | 100.00% | 100.00% |
| RC-002 Duplicate payment detection | 88,479 | 0 | 624 | 100.00% | 100.00% |
| RC-003 Missing purchase order detection | 100,000 | 0 | 312 | 100.00% | 100.00% |
| RC-004 Invoice and purchase order amount mismatch | 100,000 | 312 | 312 | 100.00% | 100.00% |
| RC-005 Missing goods receipt | 100,000 | 312 | 312 | 100.00% | 100.00% |
| RC-006 Three-way matching failure | 100,000 | 312 | 624 | 100.00% | 100.00% |
| RC-007 Unauthorized payment approval | 88,479 | 0 | 357 | 76.75% | 87.82% |
| RC-008 Segregation-of-duties violation | 88,479 | 312 | 274 | 100.00% | 87.82% |
| RC-009 Payment exceeding approval threshold | 88,479 | 312 | 268 | 100.00% | 85.90% |
| RC-010 Split purchase order detection | 99,688 | 0 | 710 | 87.89% | 100.00% |
| RC-011 Payment to inactive vendors | 88,479 | 0 | 6 | 100.00% | 85.71% |
| RC-012 Shared vendor bank account detection | 499 | 0 | 2 | 100.00% | 100.00% |
| RC-013 Employee and vendor bank account matches | 499 | 0 | 1 | Not measured | Not measured |
| RC-014 Weekend transaction monitoring | 88,479 | 0 | 312 | 100.00% | 100.00% |
| RC-015 After-hours payment monitoring | 88,479 | 0 | 312 | 100.00% | 100.00% |
| RC-016 Missing mandatory business data | 100,000 | 0 | 50 | Not measured | Not measured |
| RC-017 Unapproved vendor bank account changes | 88,479 | 0 | 312 | 100.00% | 100.00% |
| RC-018 Excessive employee expense claims | 10,000 | 0 | 1,326 | Not measured | Not measured |
| RC-019 Payment before invoice approval | 88,479 | 0 | 312 | 100.00% | 100.00% |
| RC-020 Transactions performed by inactive users | 298,167 | 0 | 125 | Not measured | Not measured |

### Persisted verification against independent SQL

The full-year USD reference queries use operational tables and no recipe labels. The SQL comparison measures implementation agreement on this ledger. It has no independent human adjudication. Times include the RC-003 worker plus queueing and serial execution of the other 19 rules, excluding SQL validation.

| Rule | SQL positive IDs | Matched | Extra | Missed | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| RC-001 | 624 | 624 | 0 | 0 | 100.00% | 100.00% |
| RC-002 | 624 | 624 | 0 | 0 | 100.00% | 100.00% |
| RC-003 | 312 | 312 | 0 | 0 | 100.00% | 100.00% |
| RC-004 | 312 | 312 | 0 | 0 | 100.00% | 100.00% |
| RC-005 | 312 | 312 | 0 | 0 | 100.00% | 100.00% |
| RC-006 | 624 | 624 | 0 | 0 | 100.00% | 100.00% |
| RC-007 | 357 | 357 | 0 | 0 | 100.00% | 100.00% |
| RC-008 | 274 | 274 | 0 | 0 | 100.00% | 100.00% |
| RC-009 | 268 | 268 | 0 | 0 | 100.00% | 100.00% |
| RC-010 | 710 | 710 | 0 | 0 | 100.00% | 100.00% |
| RC-011 | 6 | 6 | 0 | 0 | 100.00% | 100.00% |
| RC-012 | 2 | 2 | 0 | 0 | 100.00% | 100.00% |
| RC-013 | 1 | 1 | 0 | 0 | 100.00% | 100.00% |
| RC-014 | 312 | 312 | 0 | 0 | 100.00% | 100.00% |
| RC-015 | 312 | 312 | 0 | 0 | 100.00% | 100.00% |
| RC-016 | 50 | 50 | 0 | 0 | 100.00% | 100.00% |
| RC-017 | 312 | 312 | 0 | 0 | 100.00% | 100.00% |
| RC-018 | 1326 | 1326 | 0 | 0 | 100.00% | 100.00% |
| RC-019 | 312 | 312 | 0 | 0 | 100.00% | 100.00% |
| RC-020 | 125 | 125 | 0 | 0 | 100.00% | 100.00% |

### Full-year indicators, USD

| Indicator | Evaluated | Excluded | Result |
|---|---:|---:|---:|
| K01 Duplicate invoices | 99,950 | 50 | 0.62 % |
| K02 Active vendors sharing bank accounts | 498 | 0 | 0.40 % |
| K03 Incomplete onboarding | 100,000 | 0 | 0.00 % |
| K04 Missing or unauthorized purchase order | 100,000 | 0 | 0.31 % |
| K05 Three-way mismatch | 99,688 | 312 | 0.63 % |
| K06 Unit price variance | 99,688 | 312 | 0.00 % |
| K07 Payment before approval | 88,479 | 0 | 0.35 % |
| K08 Self-approved invoices | 100,000 | 0 | 0.31 % |
| K09 Approval authority breach | 100,000 | 0 | 0.31 % |
| K10 Potential split orders | 95,262 | 0 | 0.68 % |
| K11 Late settlement | 79,231 | 20,769 | 0.00 % |
| K12 Overdue outstanding amount | 100,000 | 0 | 420654836.8800 USD |
| K13 Overpayment excess | 100,000 | 0 | 755306.9500 USD |
| K14 Payment to blocked or inactive vendor | 88,479 | 0 | 0.01 % |
| K15 Top five vendors’ share of spend | 499 | 0 | 24.17 % |

## ML holdout

10,030 mature held-out invoices with 480 synthetic positives. XGBoost maximized validation recall subject to a 70% precision floor. The other candidates used validation F1. Results describe these labels only.

| Candidate | TP | FP | FN | TN | Precision | Recall | F1 | Average precision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 157 | 870 | 323 | 8680 | 15.29% | 32.71% | 0.2084 | 0.1467 |
| isolation_forest | 113 | 252 | 367 | 9298 | 30.96% | 23.54% | 0.2675 | 0.2526 |
| lof | 432 | 8621 | 48 | 929 | 4.77% | 90.00% | 0.0906 | 0.1188 |
| xgboost | 266 | 48 | 214 | 9502 | 84.71% | 55.42% | 0.6700 | 0.6052 |

### XGBoost validation trade-offs

Selected positive weight 17.47598 and score threshold 0.681572 using only training and validation data.

| Weight | Objective | Threshold | Precision | Recall |
|---:|---|---:|---:|---:|
| 1.00000 | Precision ≥ 50.00% | 0.087907 | 50.57% | 55.37% |
| 1.00000 | Precision ≥ 70.00% | 0.183734 | 71.47% | 54.34% |
| 1.00000 | Precision ≥ 85.00% | 0.296796 | 87.76% | 53.31% |
| 1.00000 | Max F1 | 0.417834 | 96.50% | 51.24% |
| 4.18043 | Precision ≥ 50.00% | 0.238613 | 50.00% | 55.37% |
| 4.18043 | Precision ≥ 70.00% | 0.432534 | 72.65% | 54.34% |
| 4.18043 | Precision ≥ 85.00% | 0.525729 | 87.54% | 53.72% |
| 4.18043 | Max F1 | 0.580939 | 89.93% | 53.51% |
| 17.47598 | Precision ≥ 50.00% | 0.544545 | 55.74% | 55.17% |
| 17.47598 | Precision ≥ 70.00% | 0.681572 | 71.93% | 54.55% |
| 17.47598 | Precision ≥ 85.00% | 0.755986 | 88.74% | 53.72% |
| 17.47598 | Max F1 | 0.798903 | 91.73% | 52.69% |

## Offline policy retrieval

| Split | Documents | Questions | Eligible | Macro precision@6 | Macro recall@6 | Relevant excerpts | Valid provenance |
|---|---:|---:|---:|---:|---:|---:|---:|
| dev | 13 | 32 | 24 | 20.83% | 87.50% | 29/38 | 38/38 |
| final | 13 | 32 | 25 | 26.00% | 86.00% | 36/52 | 52/52 |

These are v1 regression runs on previously seen fixtures. The [first hybrid run](docs/release/initial-hybrid.json) preceded the expanded-query safety correction. Generated answer correctness, claim groundedness and citation completeness are **not measured**. No external provider was called.

## Test outcomes

| Suite | Executed | Passed |
|---|---:|---:|
| Playwright fixture | 18 | 18 |
| Playwright live | 12 | 12 |
| Pytest | 1013 | 1013 |
| Vitest | 83 | 83 |

Counts include parameterized checks. Fixture and database-backed browser cases are separate. See [test details](TEST_REPORT.md) and [release decision](RELEASE_READINESS.md).
