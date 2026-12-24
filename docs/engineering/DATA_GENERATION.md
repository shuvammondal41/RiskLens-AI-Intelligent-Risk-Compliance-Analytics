# Reproducible synthetic financial data

## Source format 0016 · generator 1.1.0

Load against migration 0017. Each employee has a deterministic synthetic payroll account token and a dated source identity observation. Where the anomaly budget is positive, the generator adds a shared vendor token and one bounded suspension with a reinstatement. These observations create no application login, role or password. The effective timestamp determines the status used by the control. Do not include raw tokens in reports or logs. The [scale benchmark](../release/scale.json) used seed 20261216 and recorded 1,002 events for 1,000 employees. Earlier version notes below are historical.


All records are synthetic examples. They do not represent a real client, organization, bank account, tax identity, policy or audit conclusion. Faker generates display names; NumPy drives seeded distributions; Pandas supports calendars, reconciliation and CSV export. Financial values use integer cents and Decimal throughout ledger arithmetic.

The CLI, anomaly recipes, validation, exports, batch loader and confirmed scoped reset are implemented. **Real Faker and PostgreSQL execution remain unverified on this machine.** A controlled name-provider test generated/exported 100,000 invoice headers using real NumPy/Pandas; its measurements are explicitly qualified in [verification-generation.md](../verification-generation.md).

## Commands

From the repository root with Python 3.12:

```bash
uv pip install --python .venv/bin/python '.[dev,data]'
.venv/bin/python -m data_generation --help
.venv/bin/python -m data_generation generate
```

Default: seed 42, 100,000 posted invoice headers, 500 vendors, 1,000 employees, 10 departments, 2025-01-01 through 2025-12-31, USD, CSV, anomaly budget 0.05. Invoice lines, payments, approvals and expenses are additional records and are not counted toward the invoice target. Dates are fixed rather than derived from the machine clock.

```bash
.venv/bin/python -m data_generation generate \
  --seed 42 --transactions 100000 --vendors 500 --employees 1000 --departments 10 \
  --start 2025-01-01 --end 2025-12-31 --anomaly-rate 0.05 \
  --format csv --output data/processed/seed42

.venv/bin/python -m data_generation generate \
  --seed 99 --transactions 5000 --format jsonl --output data/processed/seed99
```

`--currency` selects one three-letter currency for the dataset. There is no FX conversion. `--anomaly-rates path.json` overrides individual scenario rates; omitted keys retain their share of the global budget. Unknown names, non-finite/out-of-range rates, insufficient workflow slots, fewer than four employees per department, invalid counts, and date windows shorter than 31 days are rejected. Existing output directories are never overwritten. No generated users, passwords or API keys are needed.

## Workflows and distributions

Each ordinary invoice has an approved PO, one goods line, goods receipt(s), a matching invoice line and independent final approval. About 20% of eligible quantity lines have partial receipts summing to the order quantity. Source payment choices produce full, partial and unpaid invoices, with delays of 2–15 business days and Net 30/45/60 terms. Payment allocations reconcile to their payment; vendor/account/approval histories support event-time investigation. Expense claims (10% of invoice count, rounded down) have employee/department/vendor references and approvals; reimbursements are not executed.

Amounts sample a clipped lognormal distribution in cents and become integers before Decimal arithmetic. Vendor selection uses a skewed lognormal activity distribution. Departments receive synthetic annual budget parameters ($5m–$50m in the default currency), and budget shares weight purchasing activity. Employee authority spans $1k/$5k/$10k/$25k/$50k, department $250k/$1m tiers and a high-cap CFO; inactive identities support explicit negative cases. These are fictional example policies, not calibrated client/industry statistics.

Month weights favor quarter ends and November/December. Weekday calendars keep ordinary events in business hours; injected timing anomalies override this. Master onboarding/account records may predate the reporting year to support historical controls. PO, receipt, invoice and expense events lie within the selected history; unpaid balances and due dates can extend beyond the reporting cutoff.

Initial limits: one goods line per PO/invoice; no tax/freight variation, credit notes, service milestones, FX or holiday calendar. Inactive/shared-bank facts can affect invoices beyond primary injection slots. Naturally arising or secondary control conditions are not an exhaustive part of injection truth. Unlabelled does not mean universally compliant or fraud-free.

## Anomalies and rates

The global rate is divided across the 16 scenario names. Per-scenario counts use floor(population × rate). Most scenarios use invoice population; inactive vendors use vendor population, and shared-bank cases count disjoint vendor pairs bounded by half the vendor population. Duplicate-invoice and split-purchase cases consume two workflow slots; others consume one. Transaction slots are disjoint across recipes, while vendor-level effects can overlap them. A small sample can legitimately have zero cases after rounding. Requested budget and realized invoice prevalence are both reported, not equated.

| JSON rate key | Injected observable fact |
| --- | --- |
| duplicate_invoices | Two distinct source invoices share vendor, business number and amount, with internally linked workflows |
| duplicate_payments | A second payment repeats business reference, amount, destination, allocation and time |
| missing_purchase_orders | Invoice/line PO links are null; the corresponding PO/receipt/approval rows are removed without orphaning references |
| missing_goods_receipts | PO/invoice remain; receipt headers/lines are absent |
| invoice_amount_mismatches | Invoice net/gross are increased while matched goods lines retain their original values |
| unauthorized_approvals | An inactive employee acts as final invoice approver |
| segregation_of_duties | Submitter and final approver are the same employee |
| approval_threshold_violations | $10,000.01 invoice approved under a $10,000 authority |
| split_purchases | Two nearby $6,000 POs share requester/vendor; combined value exceeds the example $10,000 policy threshold |
| inactive_vendors | Inactive state is effective before the vendor's period activity |
| shared_bank_accounts | Two distinct vendors share a synthetic account token |
| suspicious_amounts | Extreme $9,999,999.99 transactions against ordinary capped amount draws |
| weekend_payments | Saturday execution |
| after_hours_payments | Execution at 23:30 UTC |
| unapproved_bank_changes | Payment uses a recently added destination without approval |
| payments_before_approval | Payment executes before final invoice approval |

Example override file:

```json
{"duplicate_invoices": 0.01, "missing_goods_receipts": 0.02}
```

These are labelled test cases and recommendations for investigation, not confirmed fraud. Recipes do not claim one-to-one equivalence with every eventual control algorithm/eligibility rule.

## Output and reproducibility

```text
dataset-directory/
  operational/          # CSV or JSONL for the 15 allowed source/reference tables
  ground_truth/         # separately stored labels.jsonl, directory mode 0700
  metadata.json         # seed/config/source/library hashes, versions and measured timings
  validation_report.json
```

The root directory is private (0700). A .incomplete marker remains until the requested pipeline succeeds. Failed DB loads retain files and report failed/unknown counts rather than inventing zero or successful inserts.

Identity is deterministic from seed, business parameters, generator source hash and NumPy/Pandas/Faker versions. Each record UUID derives from that dataset namespace and its table/ordinal. Generic source identifiers and descriptions contain no scenario markers. Reproduce using the same source, library versions and environment; any source change deliberately changes the namespace. Operational files and labels have separate SHA-256 checksums. Timings/generated-at timestamps are execution metadata and are excluded from operational file checksums. CSV/JSONL physical checksums differ by format.

The validation report checks identities, source-ID uniqueness, dataset scope, foreign keys, finite Decimal fields, approval target cardinality, invoice/PO/line/receipt/payment arithmetic, declared exceptions and label references. It records monthly counts, amount quantiles, distinct labelled invoice count, label-row counts, and distinct injection groups. No amounts are fabricated to complete the report.

## Ground-truth isolation

Operational rows never contain label/scenario/group flags. Labels are separate evaluation records keyed by entity table/UUID and scenario group. Metadata/validation summaries live outside operational/. The PostgreSQL loader has an explicit source-table allowlist and never inserts labels. No labels are stored in model inputs or application settings.

`invoice_features(data)` returns only a versioned allowlist of raw amounts/currency/dates. UUID is an evaluation index, not a feature column; IDs, source ordinals, metadata, generation rates and labels must not be used as predictors. Tests mutate labels and verify unchanged features. This is a feature boundary, not a complete ML pipeline: later training must still protect temporal splits, proxy leakage, preprocessing and label joins. Synthetic evaluation cannot establish real fraud-detection performance.

## PostgreSQL loading and scoped reset

Apply migrations through current head 0017 first; loading does not create/change schema:

```bash
docker compose up --build --wait --wait-timeout 180
.venv/bin/python -m data_generation generate \
  --transactions 100000 --insert-db --batch-size 5000 \
  --output data/processed/loaded-seed42
```

The loader uses configured runtime credentials, parameterized SQLAlchemy Core batched inserts, one transaction, parent-first table order, SQL COUNT reconciliation and final ready publication. It reports committed per-table scope/new-row counts and loading time only after commit. It does not perform individual client writes per source row. Department references may be reused only if matching; existing datasets are rejected. A failed attempt requires a fresh output path on retry; no automatic destructive retry or duplicate insertion occurs.

Reset uses migration-owner credentials, exact dataset confirmation and one transaction:

```bash
.venv/bin/python -m data_generation reset \
  --dataset-id DATASET_UUID --confirm 'RESET DATASET_UUID'
```

Replace both UUID placeholders with the same actual UUID. There is no reset-all option. Only generator-tagged synthetic datasets are eligible. Downstream risk/audit/model references cause FK rejection and rollback. Organization department rows, generated files and audit history are retained; this is a scoped source reset. A safe reset audit event records the removed UUID without retaining a blocking dataset FK.

Migration 0004 allows ready-source deletion only when current_user is risklens_owner and a transaction-local token matches the dataset. Runtime clients cannot bypass guards by setting that token. Guard queries are schema-qualified with a fixed search path to resist temporary-table shadowing. These DB protections and loading performance remain unverified until real integration tests run.

## Tests and measured evidence

```bash
.venv/bin/python -m pytest tests/data_generation -q
RUN_GENERATOR_BENCHMARK=1 .venv/bin/python -m pytest \
  tests/data_generation/test_generator.py::test_default_scale_with_controlled_names -q -s
docker compose --profile test run --rm database-tests
```

The scale test deliberately stubs **display names only** and records that mode; it is not the normal Faker CLI benchmark. Real-provider and real-DB tests exist separately. See [verified measurements](../verification-generation.md) and [PROJECT_METRICS.md](../../PROJECT_METRICS.md) for exact counts, times, hashes, skips and blockers. No SQL row count/loading-time or real-Faker success is claimed from controlled file generation.

Generator 1.0.2 separates the source-row format revision (0004) from the backend migration head (0005) for load/reset readiness. Existing 1.0.1 benchmark artifacts are retained unchanged. New generator identities include the changed loader/source hash, as required by provenance; no new 100k generation benchmark is claimed. Loader compatibility is source-updated; real PostgreSQL execution remains unverified.
