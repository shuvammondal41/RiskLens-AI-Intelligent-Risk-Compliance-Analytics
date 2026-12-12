# Data quality verification — 2026-12-10

This is offline parser/rule evidence, not HTTP/PostgreSQL acceptance. Python 3.12.13, macOS-27.2.1-arm64-arm-64bit, standard-library CSV/ZIP/XML/Decimal, locally available PyTest 9.1.1. No new dependency, external provider, real client data or hidden parser substitute was used.

## Commands and actual outcomes

| Command | Actual result |
| --- | --- |
| `.venv/bin/python -m pytest tests/governance tests/controls tests/data_generation tests/test_schema_source.py tests/test_env_setup.py -q` | Exit 0; **225 passed / 3 skipped in 1.02 s** |
| `RUN_QUALITY_SCALE=1 QUALITY_REPORT=reports/generated/quality-scale-verified.json .venv/bin/python -m pytest tests/governance/test_scale.py -q` | Exit 0; **1 passed in 0.33 s** |
| `PYTHONPATH=backend .venv/bin/python -m app.modules.governance.validate_file data/samples/invoices.csv --reference data/samples/reference.json --as-of 2025-12-31 --output reports/generated/quality-sample-verified.json` | Exit 0; seven rows, actual counters below |
| `ruff check backend tests data_generation infra` | Exit 0; all checks passed |
| `ruff format --check backend tests data_generation infra` | Exit 0; 83 files already formatted |
| `.venv/bin/python -m compileall -q backend data_generation tests infra` | Exit 0 |
| `.venv/bin/python -m pytest tests/backend -q` | Exit 4; conftest failed because fastapi is not installed; no API/DB tests ran |
| `.venv/bin/python -m mypy` | Exit 1; module not installed |
| `command -v docker; command -v psql` | Exit 1; neither executable present; no SQL/container command ran |

Ruff used the existing cached 0.16.4 binary at `/Users/shuvam/.cache/uv/wheels-v3/pypi/ruff/ruff-0.16.4-py3-none-macosx_11_0_arm64/ruff-0.16.4.data/scripts/ruff`. Three default-command skips: real Faker provider, opt-in original generator scale case, and opt-in data quality scale case. The latter ran separately; the earlier 100k generator/control reports were not modified or rerun. These commands are a selected available regression suite, not a passing full backend suite. New governance behavior contributes 92 passing default cases; existing 133 cases still pass. The nine new backend HTTP/integration cases remain unexecuted.

## Retained 10k pipeline measurement

The benchmark source is tests/governance/test_scale.py. It constructs 10,000 original synthetic invoice-header records with matching independent fixture references; fixed overlapping fault schedules use divisors 101 (gross arithmetic), 137 (unknown vendor), 173 (invalid calendar date), 211 (currency mismatch), 251 (missing approval), and 307 (copy previous record). These schedules are explicit test cases, not estimated enterprise prevalence or fraud labels. No score/threshold tuning was used. Both duplicate group members remain visible.

| Measurement | Verified result |
| --- | ---: |
| Enabled rules / dimensions | 18 / 8 |
| CSV bytes / rows validated | 2326508 / 10000 |
| Failed rule-row checks | 520 |
| Distinct rejected rows / rows without failures | 378 / 9622 |
| Not-evaluated rule-row checks | 156 |
| Rule validation + scoring duration | 0.124039375 s |
| End-to-end fixture construction/CSV parse/validation/hash | 0.292486167 s |
| Equal-dimension quality score / evaluated coverage | 99.70 / 99.91% |
| PostgreSQL inserted/rejected/review counts | Not measured |
| SQL/HTTP loading/validation time, peak memory, concurrency | Not measured |

Rule duration excludes reference hash computation and storage; end-to-end excludes report serialization/write. Single process; no concurrency or memory benchmark. Quality score methodology is in [DATA_QUALITY.md](../DATA_QUALITY.md). Rows without failures can still have unavailable checks; score is not accuracy. SQL receipt of these records is not inferred from files or in-memory counters.

| Rule | Passed | Failed | Not evaluated |
| --- | ---: | ---: | ---: |
| DQ-001 | 10000 | 0 | 0 |
| DQ-002 | 10000 | 0 | 0 |
| DQ-003 | 10000 | 0 | 0 |
| DQ-004 | 9942 | 58 | 0 |
| DQ-005 | 10000 | 0 | 0 |
| DQ-006 | 10000 | 0 | 0 |
| DQ-007 | 9936 | 64 | 0 |
| DQ-008 | 9936 | 64 | 0 |
| DQ-009 | 9927 | 73 | 0 |
| DQ-010 | 10000 | 0 | 0 |
| DQ-011 | 9960 | 40 | 0 |
| DQ-012 | 9951 | 49 | 0 |
| DQ-013 | 9888 | 72 | 40 |
| DQ-014 | 9900 | 100 | 0 |
| DQ-015 | 9942 | 0 | 58 |
| DQ-016 | 10000 | 0 | 0 |
| DQ-017 | 9942 | 0 | 58 |
| DQ-018 | 10000 | 0 | 0 |

Scale report: reports/generated/quality-scale-verified.json, SHA-256 `16f985a66661eb56fcb0556e5eeab546509dcde54a79e1cd89bd16ff92299fcc`. CSV SHA-256 `8c2cf1d0a21134469b869c13a9178b23231d75016588042d4e106f3b1e075938`; reference facts SHA-256 `666ca44381128d462880baca70acd9300aef15649b0f6d59a59a1a23866fabdd`. The report includes executed parser/rule/test source hashes. Frozen source/test/migration copy: reports/generated/quality-source-verified/ with manifest.json. Check log: reports/generated/quality-checks.json. Initial/development/release reports were retained; final verified report follows the canonical-parameter regression fix, and is not the fastest-run selection.

## Sample and schema results

Seven-row sample: 7 validated, 17 failed checks, 6 rejected rows, quality 86.62, coverage 97.62%; validator 0.000187625 s; CLI file read/parse/reference/validation/hash 0.001943583 s (write excluded). Sample report SHA-256 `bd2c84e668459120cf3bb2b05ead8bfca1d1aa3c6279c6791601acbaded36cd2`. Source CSV SHA-256 `fd2aba85054a9d6309a2317e5b509feed71a8bd1ce6480710f7f700c3d001d47`. This explicitly faulty demonstration is not a clean-data acceptance benchmark; fixture reference IDs do not automatically exist in SQL.

Source inventory passed for migration chain through 0006: **44 tables, 125 FKs, 125 view-only associations, 136 explicit indexes, 68 unique constraints, 101 checks**. Dictionary and ER inventories match; this does not prove mapper configuration, grant enforcement, migration application, rollback, actual inserted counts or NUMERIC round trips. No credentials or generated source records were added to tracked configuration. The small committed sample is explicitly synthetic.

## Open gates and risks

Install the pinned backend/dev dependencies and resolve the existing transitive lock/environment issue. On disposable PostgreSQL/pgvector, run clean upgrade/metadata parity, upload byte preservation, reference/scoped reads, validation fingerprint deduplication, atomic audit failures, append-only privileges and rollback/reupgrade. Run HTTP tests and real auth/session/object isolation before enabling uploads. The source includes opt-in DB and denied-access tests, but missing packages prevented their execution.

Authentication remains unimplemented, so real business routes default to 401. No frontend upload UI, automatic canonical import, malware scanning, unbounded file support, legacy XLS, third-party tax/commercial verification or business-wide data profiling was added. The first contract covers invoice headers only. Deployment-wide admission/rate limits, upload/report retention, restore and multi-user load checks remain release gates. No production security, data accuracy, fraud detection or availability claim is made.

Documentation/source checks also passed: 25 root/supporting Markdown files have valid local links and balanced code fences; eleven governance route definitions were counted from AST (not live OpenAPI); all measured source hashes match retained files; `.env` and generated reports are ignored by Git. No full secret/dependency scan or frontend rerun was performed in this slice.
