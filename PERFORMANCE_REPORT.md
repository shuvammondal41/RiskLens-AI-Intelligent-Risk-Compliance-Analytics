# RiskLens AI performance report

## Local measurement on 17 December 2026

[100,000-invoice samples](docs/qa-scale.json) · [5,000-invoice samples](docs/qa-benchmark.json) · [Workload implementation](tests/benchmark.py) · [Cluster harness](tests/local_qa.py)

Apple M4, 10 CPU cores, 16 GiB RAM, arm64 macOS 27.2.1. Native processes, no container, one client, one request at a time. Python 3.12.13, PostgreSQL 16.2, pgvector 0.6.2, schema 0015, SQLAlchemy 2.0.48, psycopg 3.3.3, NumPy 2.2.6 and scikit-learn 1.7.2. PostgreSQL used a local Unix socket and its default initialization settings with UTC time. No host isolation or cache flush between calls.

## 100,000 posted invoices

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

The transaction request spent a median 155 ms retrieving a deep page. Test a cursor on invoice date and ID against the existing offset API before changing pagination. The ingestion log flagged frequent WAL checkpoints, including a 26-second interval. Check WAL capacity and storage throughput on the deployment target before tuning. Generation, ingestion and worker execution each have only one observation at this size. No concurrent workloads were deliberately scheduled during this run.

## Earlier 5,000-invoice reference

This baseline preceded the latest dashboard scope and assessment-query changes. Population sizes, page depth and training counts also differ. The two runs cannot isolate the effect of a code change.

| Workload | Timed calls | Warmups | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: |
| Generate 5,000 invoices and related records | 3 | 0 | 409.368 | — |
| Ingest 56,702 rows and commit | 1 | 0 | 2392.293 | — |
| RC-003 reference SQL, 15 matching invoices | 50 | 5 | 2.733 | 2.803 |
| RC-003 application worker | 1 | 0 | 517.748 | — |
| Transactions API, 50 posted rows at offset 2,500 | 50 | 5 | 7.430 | 7.987 |
| Executive dashboard API, calendar 2025 | 30 | 3 | 7.705 | 7.937 |
| Isolation Forest inference, batch of 100 | 100 | 5 | 1.131 | 1.162 |
| Offline retrieval and citation response | 50 | 5 | 2.202 | 2.291 |
| Audit PDF API, 10 findings, 6 pages | 30 | 3 | 5.152 | 5.568 |

Each sample uses the monotonic performance counter in nanoseconds, recorded in milliseconds to four decimal places. Warmups are excluded. The p95 is the observation at rank ceil(0.95 × n), withheld below 20 samples. One-call measurements are individual observations. Every timed API request required success. The first development run stopped on a dashboard SQL error. The table reports the complete rerun after fixing the grouping expressions and scope filters.

## What was measured

- Both populations use Faker 37.12.0, seed 20261216, calendar 2025 and a 5% anomaly injection budget. The earlier run used 100 vendors, 100 employees and five departments. The budget does not measure detected prevalence. Validation and CSV manifest creation fall outside generation and load timing. Ingestion uses batches of 1,000, per-table count checks, publication and commit.
- All 5,000 posted invoice headers in dataset `0e4df0f6-c6b3-5fb9-872a-f07a6c18a4ff` summed to **USD 162,263,809.6100** using Decimal. Dashboard count and amount matched. The parsed PDF contained the same amount and the last synthetic finding. No payment amounts, lines or loss estimates were added.
- The reference SQL uses a dataset-qualified left join to purchase orders for posted invoices in the period. Its returned identifiers matched the worker's persisted exceptions exactly. The standard worker reads the snapshot, evaluates Python rules and commits results. Enqueue time is excluded. The SQL check covers one rule and cannot estimate end-to-end execution of all 20.
- FastAPI TestClient used authenticated admin requests with an actual database and application role. Login, network, TLS, browser rendering and PDF parsing are excluded. The dashboard has invoice volume but sparse subsidiary data. Newly created findings and worker completion fall outside 2025. The PDF uses an engagement tied to the same dataset and period, with no bulk attachments.
- A 100-tree Isolation Forest (seed 42, one job) and preprocessing were fit on 70,079 rows in the large run and 3,506 in the earlier run, all dated before 1 October 2025. The measured call transforms and scores the latest 100 feature rows and applies a fixed threshold of 0.5. Feature construction, training, model loading and SHAP are excluded. No accuracy or deployment claim follows.
- The offline policy query asks “What purchase order approval is required?” Each call reads and parses 10 synthetic documents, chunks them into 20 candidates, applies local access rules, ranks text and returns citations. This does not measure vector search, remote generation or network latency.

## Reproduce

Follow the Python setup in [TEST_REPORT.md](TEST_REPORT.md). From the repository root, use a fresh output path.

```sh
.venv/bin/python tests/local_qa.py benchmark reports/generated/qa-local.json
.venv/bin/python tests/local_qa.py benchmark reports/generated/qa-scale.json --transactions 100000
```

The harness initializes a separate empty cluster and removes it after the run. The JSON contains package versions, configuration, corpus hashes, operational checksum and every timing. Compare distributions only when inputs and the execution environment match. The worker and ingestion are the least characterized timings. Repeat on fresh clusters and run concurrent network clients against the deployment database before setting service objectives. No manual-processing comparison or savings estimate was made.
