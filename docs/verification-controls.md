# Control verification — 2026-12-10

**Historical run.** See the [v5 scale ledger](../PROJECT_METRICS.md) and [reference methodology](release/README.md) for the current results.

The detector executed all twenty controls against the unchanged retained synthetic dataset. Numeric source generation used real NumPy/Pandas with explicitly stubbed display names; real Faker generation is still unverified. PostgreSQL persistence/API behavior was not executed. These are recipe-reference, invoice-level comparisons, not fraud accuracy or client assurance.

## Retained source and command

Dataset: `12cd4b0f-60d5-5d8b-9fb8-e0b677b78b46`, generator 1.0.1, 100,000 invoice headers / 1,125,724 operational rows, seed 42 and January–December 2025. [Generator provenance](verification-generation.md) records its original file/config hashes. Operational file SHA-256 checks are verified before evaluation; labels are read and hash-checked only after every control finishes. No generator source, source record, label or detector threshold was changed to improve metrics.

```bash
PYTHONPATH=backend .venv/bin/python -m app.modules.risk.controls.evaluate \
  data/processed/controlled-names-12cd4b0f-60d5-5d8b-9fb8-e0b677b78b46 \
  --output reports/generated/controls-evaluation-release.json
```

Exit 0. Output refuses overwrite; use a new output name to reproduce. Report: ignored reports/generated/controls-evaluation-release.json; frozen execution sources and manifest: reports/generated/controls-release-source/. Earlier development evaluations are retained separately; they were not silently overwritten.

Report SHA-256: `1d567ecee9ec91aa15a010736eb8c8f96c8d393ec7d937b1de34684fae8f6c87`.

Environment: Python 3.12.13, macOS-27.2.1-arm64-arm-64bit, arm64. Single local synchronous process; no concurrency or peak-memory measurement. CPU model was not independently inventoried.

All-control detection wall time: **40.397939500 seconds**. End-to-end CSV reading, context building, execution, evaluation and exposure: **45.855271167 seconds** (report writing excluded). The sum of per-control processed populations is **1,808,320**; this overlaps the same records and is not a distinct transaction count. Context/CSV load is excluded from per-control durations. These are not SQL worker/load timings or a fully accepted NF08 benchmark.

## Per-control observed results

TP/FP/FN below compare projected invoice IDs to injected recipe labels. FP means **provisional extra detection**, not a human-confirmed false alarm. Populations differ by rule; vendor and payment results project onto invoices. N/E denotes target records not evaluated because evidence was unavailable. A dash means no positive reference, not zero errors or a perfect score.

| Control | Processed | Exceptions | N/E | TP | FP | FN | Precision | Recall | Rule seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RC-001 | 100000 | 624 | 0 | 624 | 0 | 0 | 1.000000 | 1.000000 | 0.384342 |
| RC-002 | 88795 | 624 | 0 | 312 | 0 | 0 | 1.000000 | 1.000000 | 0.360521 |
| RC-003 | 100000 | 312 | 0 | 312 | 0 | 0 | 1.000000 | 1.000000 | 0.162384 |
| RC-004 | 100000 | 312 | 312 | 312 | 0 | 0 | 1.000000 | 1.000000 | 0.468727 |
| RC-005 | 100000 | 312 | 312 | 312 | 0 | 0 | 1.000000 | 1.000000 | 0.325917 |
| RC-006 | 100000 | 312 | 312 | 312 | 0 | 312 | 1.000000 | 0.500000 | 0.540529 |
| RC-007 | 88795 | 590 | 0 | 278 | 312 | 34 | 0.471186 | 0.891026 | 0.577477 |
| RC-008 | 88795 | 275 | 312 | 275 | 0 | 37 | 1.000000 | 0.881410 | 0.542525 |
| RC-009 | 88795 | 272 | 312 | 272 | 0 | 40 | 1.000000 | 0.871795 | 0.576000 |
| RC-010 | 99688 | 680 | 0 | 624 | 56 | 0 | 0.917647 | 1.000000 | 18.181729 |
| RC-011 | 88795 | 96 | 0 | 96 | 0 | 10 | 1.000000 | 0.905660 | 0.215723 |
| RC-012 | 497 | 2 | 0 | 211 | 0 | 0 | 1.000000 | 1.000000 | 7.557893 |
| RC-013 | 497 | 0 | 497 | — | — | — | — | — | 7.421905 |
| RC-014 | 88795 | 312 | 0 | 312 | 0 | 0 | 1.000000 | 1.000000 | 0.181499 |
| RC-015 | 88795 | 312 | 0 | 312 | 0 | 0 | 1.000000 | 1.000000 | 0.189270 |
| RC-016 | 100000 | 0 | 0 | — | — | — | — | — | 0.160034 |
| RC-017 | 88795 | 312 | 0 | 312 | 0 | 0 | 1.000000 | 1.000000 | 0.284777 |
| RC-018 | 10000 | 1071 | 0 | — | — | — | — | — | 0.912227 |
| RC-019 | 88795 | 312 | 0 | 312 | 0 | 0 | 1.000000 | 1.000000 | 0.448603 |
| RC-020 | 298483 | 0 | 298483 | — | — | — | — | — | 0.827966 |

RC-006 misses 312 header-only amount changes because its line values remain matched; RC-004 detects those header differences. RC-007/008/009/011 miss labelled unpaid invoices outside their executed-payment population. RC-007 also detects 312 missing prepayment invoice approvals labelled under a different recipe. RC-010 flags 56 additional invoices from naturally occurring split-like purchasing. These results were retained. RC-013/016/018/020 have no positive recipe reference; RC-013 also lacks employee bank tokens, RC-020 lacks application-user links, and RC-018 finds high monthly expense accumulation without an adjudicated label oracle. No single suite accuracy is computed by adding overlapping control outcomes.

Exposure helper measured 5,989 unique gross obligations and USD **18170983.8900** at risk, after overlap deduplication. It is neither a loss estimate nor recoverable duplicate settlement. This local artifact contains one currency; no FX total is implied.

## Execution checks

| Command/check | Actual result |
| --- | --- |
| `.venv/bin/python -m pytest tests/controls tests/data_generation tests/test_schema_source.py tests/test_env_setup.py -q` | 133 passed / 2 skipped in 0.94 s, exit 0. 104 control cases (80 rule/category cases + 24 focused checks), 27 generator cases and 2 source/environment cases. Real Faker and ordinary opt-in scale cases skipped; prior generation scale evidence is separate. |
| Ruff check backend/tests/data_generation/infra | Passed, exit 0; all source paths included |
| Ruff format --check backend/tests/data_generation/infra | Passed, exit 0; 70 Python files formatted |
| compileall backend/tests/data_generation/infra | Passed, exit 0; syntax only |
| Standalone schema source inventory | Passed: 41 tables, 118 FKs, 129 explicit indexes; 67 unique and 91 CHECK constraints. Not SQL introspection. |
| `.venv/bin/python -m pytest tests/backend -q` | Exit 4 loading backend conftest: FastAPI unavailable. API, mapper, PostgreSQL migration/worker/permission/concurrency/review tests did not execute. |
| `.venv/bin/python -m mypy` | Unavailable: No module named mypy; strict type checking unverified. |
| Docker / PostgreSQL | docker and psql unavailable; no migration, queue, SQL row count or DB timing claimed. |

Additional verification gates: install pinned dependencies and resolve lock; apply/rollback/re-upgrade 0005 on disposable PostgreSQL; execute worker deduplication, crash/race/revocation and review concurrency tests; integrate and test JWT/session authentication before exposing protected routes. No HTTP route acceptance or deployed-control count is claimed from source presence.

## Executed source hashes

- `engine.py`: `855ad0d39c338352ec32724bc25333ea4b04f4ae5778adb1cca11b12239cb272`
- `registry.py`: `a81ebc9360ed641c8b3de5637eec3bc0ce2e5e07ac334f5011ffef82a9cd9c53`
- `evaluate.py`: `cceb84e2cd675adf5c7502388ac23d44b8d6d374a914697ff5cf156fa9fd7642`

Final compatibility inspection found load/reset compared the source format revision directly to Alembic head. Generator 1.0.2 now checks the current backend migration head independently, preserving source format 0004 and the retained 1.0.1 evaluation dataset. The available generator tests were rerun after this fix; no SQL-loading or regeneration benchmark is inferred. The evaluator/rule hashes above are unchanged. Root/docs Markdown links and fences passed for 23 files, and ignored status of .env, financial artifacts and raw reports was confirmed.
