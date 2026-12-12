# Automated control execution

RiskLens implements RC-001 through RC-020 in the [risk-control matrix](../RISK_CONTROL_MATRIX.md). Registry version 1 is original illustrative policy, not a representation of a client's controls. Detection is deterministic Python over normalized operational snapshot rows, with Decimal arithmetic and indexed relationship lookups. PostgreSQL owns source integrity, durable work, exceptions and reviews. No new external service or AI dependency is introduced.

## Scope and lifecycle

`Snapshot(tables, Scope(start, end, as_of, department_id))` accepts operational rows only. Reporting dates are inclusive UTC dates; as-of is an explicit aware timestamp at or after the reporting end date. Only posted invoices, approved POs and executed payments are eligible. Expense tests use submitted/approved/paid claims. Cancelled/void/reversed records are outside those populations. Results include eligible records processed, duration, exceptions and not-evaluated targets/reasons. Zero coverage is not a clean control opinion.

Related facts before the start date remain available for duplicate and split-order context, monthly expense accumulation, approvals and vendor/bank history. Cumulative three-way quantities use the entire source through as-of, net of returns. There is no implicit FX conversion, local holiday calendar, historical employee activation timeline or service/milestone procurement model. RC-004 compares PO unit prices times billed quantities to invoice net goods, supporting partial invoices; RC-006 separately checks cumulative quantities and line prices. Header-only mismatches are intentionally not detected by RC-006.

Department scope restricts invoice, PO and expense facts before execution. Payments spanning more than one department are excluded from department-scoped execution; they require an organization-wide authorized run. Global vendor/bank master reference IDs may be compared, with bank tokens omitted from evidence. Shared-account tests cover vendors referenced by in-scope invoices, not an assertion that every unused vendor was evaluated. RC-007/008/009 test payment release plus its linked invoice authority; unpaid invoices are outside those payment-release populations. RC-020 covers invoice submission, PO request, payment creation and expense claims. An employee without an application-user link is not evaluated for RC-020. An employee with no bank token is not a negative match for RC-013.

## Persistence and recovery

`POST /api/v1/control-runs` validates 1–20 distinct registered controls, supported policy overrides, scope and a ready source snapshot. Each definition persists its registry metadata and implementation hash. Its version must increase if implementation changes. A unique fingerprint covers definition/version, source checksum, effective parameters and scope. Identical requests across actors reuse the same durable run/exception set; changing policy or scope creates a separate auditable execution. No audit finding is automatically created from an exception.

The database queue is bounded to 50 pending controls per actor. A worker selects the oldest queued row with `FOR UPDATE SKIP LOCKED`. Its database lock acts as the lease: worker death rolls back to queued. The worker verifies current user/role/scope and implementation version, loads at most 2 million operational rows, executes, inserts exceptions in batches of 5,000 and commits completion/evidence/audit together. Failed work rolls back all partial exceptions and records a sanitized failed status in a new transaction. Retry is explicit and audited. No request-lifetime background task can publish a partial result. Database statement timeout is 30 seconds per worker query; wall-clock cancellation/resource scheduling and a polling daemon remain future operational work.

Runtime cannot update/delete exception evidence or review rows. An independent active auditor submits confirmed/dismissed/needs_information and a rationale, referencing the last review ID. An advisory lock plus stale-review comparison prevents lost updates. Confirmed means reviewed exception, never automatically confirmed fraud. History remains append-only; schema owners retain maintenance authority. Audit writes share transactions with enqueue/completion/review/retry.

## API inventory

All routes below are protected. Authentication has not been implemented in the prior phase: production requests receive 401 until trusted authentication middleware supplies `request.state.authenticated_user_id`. A caller cannot choose an identity or role via headers/body. The dependency reloads active database user/role/department; all non-admin users require a department. This is an integration boundary, not a working JWT login or production-ready access claim. Test dependency overrides are test-only.

| Method | Path under /api/v1 | Behavior |
| --- | --- | --- |
| GET | /controls | List twenty definitions, objectives, parameters and policy metadata |
| POST | /control-runs | Queue one or a selected batch; admin/analyst, department bounded |
| GET | /control-runs?dataset_id=… | Scoped history, limit 1–100 and bounded offset |
| GET | /control-runs/{id} | Status, provenance, parameters and summary |
| GET | /control-runs/{id}/results | Paginated exceptions, target and conclusion; evidence is separate |
| GET | /control-runs/{id}/coverage | Paginated not-evaluated IDs and reasons |
| GET | /control-runs/exposure?run_ids=… | Unique gross obligation totals across up to 20 completed runs with identical dataset/scope |
| GET | /control-exceptions/{id}/evidence | Scoped original evidence; viewers denied |
| GET | /control-exceptions/{id}/reviews | Latest 100 dispositions, deterministic order |
| POST | /control-exceptions/{id}/reviews | Independent auditor disposition, previous-review conflict check |
| POST | /control-runs/{id}/retry | Audited failed-run retry; admin or original analyst |

Example queue payload, after identity integration and dataset loading:

```json
{
  "dataset_id": "<ready-dataset-uuid>",
  "controls": ["RC-001", "RC-006", "RC-010"],
  "start": "2025-01-01",
  "end": "2025-12-31",
  "as_of": "2025-12-31T23:59:59.999999Z",
  "parameters": {"RC-010": {"threshold": "10000", "window_days": 1}}
}
```

Financial values and thresholds are decimal strings. Unknown parameters, NaN/infinity, floating monetary parameters, negative tolerances, invalid hours and unsupported required fields fail validation. The registry distinguishes policy_violation and pattern; severity is a versioned example policy, not a fraud probability.

## Exposure and evaluation

Never add per-control monetary summaries. The aggregate uses one invoice gross per source invoice ID/currency, regardless of how many invoice/payment/PO/vendor alerts project to it; expense claim IDs are separate obligations. Unlinked exceptions remain unquantified. This is the gross population at risk, not proven loss, duplicate-payment excess, a cash-balance reconciliation or an FX-consolidated total. Split/duplicate source documents may represent distinct records for the same real obligation and require human reconciliation.

The offline evaluator verifies operational file checksums, fixes all detections, and only then reads the separate ground-truth file. Results project to invoice IDs for comparison across controls. No labels enter rule parameters or detection inputs. The retained generator labels identify injected recipes, not all policy exceptions: false positives are provisional extra detections relative to that reference. RC-013/016/018/020 have no positive recipe reference and are reported as not scored rather than perfect detection. RC-006, unpaid invoices and naturally recurring split-order patterns retain their false negatives/extra detections. No dataset mutation or metric-driven threshold selection was performed.

## Commands

From the project root after installing the pinned backend dependencies:

```bash
.venv/bin/python -m pip install '.[dev,data]'
.venv/bin/alembic upgrade head
PYTHONPATH=backend .venv/bin/python -m app.modules.risk.controls.worker
# Or drain queued work inside the existing backend image:
docker compose run --rm api python -m app.modules.risk.controls.worker

.venv/bin/python -m pytest tests/controls -q
.venv/bin/python -m pytest tests/backend/api/test_controls.py -q
# Only on the configured disposable-DB test environment:
RUN_MIGRATION_TESTS=1 .venv/bin/python -m pytest tests/backend/integration/test_control_execution.py -q

PYTHONPATH=backend .venv/bin/python -m app.modules.risk.controls.evaluate \
  data/processed/controlled-names-12cd4b0f-60d5-5d8b-9fb8-e0b677b78b46 \
  --output reports/generated/controls-evaluation-new.json
```

The evaluator refuses to overwrite an existing report. The retained source has explicitly stubbed display names and real numeric data. Evaluation requires only standard-library Python and that retained CSV artifact; the ordinary data generator still requires real Faker. Actual commands and measured results are in [control verification](verification-controls.md). SQL queue/locking/migrations/privileges and API tests have not executed locally because backend dependencies and Docker/PostgreSQL are unavailable.
