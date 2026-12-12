# Synthetic generation verification

Recorded 2026-12-10, Python 3.12.13, macOS-27.2.1-arm64-arm-64bit. No production/client data or external application writes were used. Source remains uncommitted.

## Environment and execution modes

Normal PyPI installation failed with DNS/connection errors. Existing local wheel caches supplied real NumPy 2.5.4, Pandas 3.1.1 and PyTest 9.1.1 into the project environment without network access or modification of global installations. Faker was unavailable in those caches. The default CLI stopped with exit 2 and a missing-faker message; no silent provider fallback exists.

Core tests explicitly stub only Faker's display-name methods. Financial generation, randomness, calendars, validation and exports use real NumPy/Pandas/Decimal. The separate real-Faker reproducibility test is skipped. The controlled scale test is deliberately qualified; it does not establish normal Faker startup/performance or PostgreSQL acceptance.

## Controlled 100k run

Command:

```bash
RUN_GENERATOR_BENCHMARK=1 .venv/bin/python -m pytest \
  tests/data_generation/test_generator.py::test_default_scale_with_controlled_names -q -s
```

Actual result: **1 passed** (retained benchmark metadata records the individual measured scopes below). Seed 42; 100,000 invoices; 500 vendors; 1,000 employees; 10 departments; USD; 2025-01-01 through 2025-12-31; anomaly budget 0.05. Generation means the generate() call; imports, validation and export are separate scopes.

| Measurement | Observed result |
| --- | ---: |
| Generated and independently CSV-counted invoice headers | 100,000 |
| Operational/reference rows across 15 tables | 1,125,724 |
| Generation | 7.503705667 s |
| Validation | 6.814416750 s |
| CSV export/checksums | 9.194818083 s |
| Validation errors | 0 |
| Distinct labelled invoices | 5,295 (5.295%) |
| Ground-truth label rows across entities | 9,058 |
| Scenario kinds present | 16 |
| Database inserted rows / loading time | Not measured |
| Real Faker provider / default CLI success | Not verified |

There are 312 injection groups for each of 14 transaction-level recipes, one inactive-vendor group and one shared-bank pair: 4,370 groups. Duplicate/split cases involve multiple invoices and master-data effects overlap, so group/label/invoice counts differ. Amount quantiles (observed after injection) are 1218.5700, 6000.0000 and 22380.4400 at the selected 50th/90th/99th percentile order statistics. All 12 months contain invoices; these are synthetic distributions, not client metrics.

| Table | Generated rows |
| --- | ---: |
| departments | 10 |
| employees | 1,000 |
| vendors | 500 |
| vendor_status_events | 501 |
| vendor_bank_account_history | 812 |
| purchase_orders | 99,688 |
| purchase_order_items | 99,688 |
| goods_receipts | 118,226 |
| goods_receipt_items | 118,226 |
| invoices | 100,000 |
| invoice_items | 100,000 |
| payments | 88,795 |
| payment_allocations | 88,795 |
| expense_claims | 10,000 |
| approval_records | 299,483 |

The local artifact is `data/processed/controlled-names-12cd4b0f-60d5-5d8b-9fb8-e0b677b78b46/`, containing operational CSVs, separate labels, metadata and validation. The consolidated record is ignored `reports/generated/generator-controlled-benchmark.json`. SHA-256 provenance:

- Dataset config: `176fe9577eb4f584ed68baf264d460323b4ea66117ab8b7ce429d4565ffbb7ad`.
- Generator source at measured run: `c3f4dedb46d717106d0593d19f4225b796297be4569e5f9f315ff90e6d5ebd60`.
- Operational file-checksum aggregate: `ac7554b5749659c7586ee12d903008d274e1cd0a96a3bb3650bd6fffa72a2112`.
- Labels: `18173035b8d0753a596d7afdec791641fd19c5f09c4e98bfb05a9729fc6de97e`.

Exact generator/test source was retained under that artifact's verification_source/ and its generator hash checked against the measured generator version 1.0.1. These hashes identify the measured source snapshot, not every subsequent edit. Artifacts/labels are ignored and private locally; this curated summary survives a clean checkout.

## Other checks and remaining gates

The ordinary core suite passed with controlled display names. It exercises reproducibility/different seeds, all 16 observable recipes, references, Decimal consistency, CSV/JSONL hashes, feature-label isolation, input bounds, output non-overwrite, reset confirmation and failed-load reporting. Final command `.venv/bin/python -m pytest tests/data_generation -q`: **27 passed, 2 skipped in 0.97 s**, exit 0. Ruff check and compileall passed; standalone schema inventory remained 40 tables / 116 FKs / 127 indexes. Real Faker and opt-in scale testing are skipped in an ordinary run; scale was executed separately as above.

The database test could not collect because FastAPI is absent; Alembic is absent and Docker is not installed. Consequently schema 0004, real batch inserts, SQL row-count reconciliation, loading time, privilege bypass denials and actual reset have **not** been executed. Their PostgreSQL tests remain opt-in in database-tests. Source lint/format/syntax and documentation checks do not substitute for them.

Next: install pinned Faker/backend dependencies with package access restored, run the normal CLI against migrated PostgreSQL, retain SQL-confirmed counts/times, and run the integration profile. No model performance, fraud-detection accuracy, production readiness or financial benefit is implied by these synthetic records.

An earlier controlled run is preserved in reports/generated/generator-controlled-before-export-tuning.json with its own exact source snapshot. Its CSV export took 133.993945208 s; timestamp serialization was then adjusted before the version 1.0.1 measurement above. These are local single runs, not statistical performance guarantees.

Final auxiliary checks: Ruff format check passed for 55 files; Markdown local-link/fence checks passed across 20 root/docs files; CLI help passed. `.env`, generated datasets and generated reports are ignored. Default 100k CLI exit 2 (Faker missing); database integration collection exit 4 (FastAPI missing). No SQL insertion/reset occurred. Exact local summary: reports/generated/generator-checks.json.
