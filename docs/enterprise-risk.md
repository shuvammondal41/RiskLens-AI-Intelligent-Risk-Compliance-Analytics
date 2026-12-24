# Enterprise risk API and development workflow

The [methodology](audit/RISK_METHODOLOGY.md) defines scoring, review independence and limitations. No frontend screen or new service is introduced. Existing identity, database sessions, audit logs, control mappings and model alerts are reused. Protected routes currently return 401 without trusted authentication middleware; client identity/role headers are never trusted.

## API source contract

All paths prefix /api/v1. Every read is scoped to the actor's department except admin; policy configuration is organization-wide reference data. Risk dataset/department are immutable. IDs are UUIDs, amounts/effectiveness decimal strings, dates ISO, timestamps timezone-aware. Every write to an existing risk supplies its current positive integer `version`; conflicts return 409. Viewer is read-only and cannot read evidence snapshots. Analyst writes require current ownership; auditor review must be independent. No DELETE endpoint exists.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /risk-policies/template | Explicitly illustrative default config, not installed/approved policy |
| POST | /risk-policies | Admin creates immutable validated config version |
| GET | /risk-policies | Version-descending configuration history; limit/offset |
| GET | /risk-categories?policy_id=… | Category catalog for exact policy |
| POST | /risks/score | Nonpersisted preview from exact policy/category, ratings, effectiveness, optional appetite and amount/currency |
| POST | /risks | Complete risk profile, code, dataset/department, rationale |
| GET | /risks?dataset_id=… | Scoped register, optional status, bounded pagination |
| GET | /risks/heatmap?dataset_id=…&as_of=… | 25 populated inherent cells, stale/legacy coverage |
| GET | /risks/trends?dataset_id=…&start=…&end=… | Monthly as-of active portfolio counts and comparable mean |
| GET | /risks/{id} | Profile, latest assessment snapshot, freshness and review state |
| PUT | /risks/{id} | Complete editable profile replacement, version and rationale |
| POST | /risks/{id}/assessments | Append score/judgment with version and rationale |
| GET | /risks/{id}/assessments | Immutable assessments, latest first, bounded pagination |
| POST | /risks/{id}/actions | review/accept/escalate/mitigate/close/reopen, version/rationale |
| POST | /risks/{id}/controls | Map existing control_definition_id/version, rationale |
| GET | /risks/{id}/controls | Associated definition versions; max 100 |
| POST | /risks/{id}/evidence | note/control/anomaly/audit target and description, version |
| GET | /risks/{id}/evidence | Preserved scoped evidence snapshots/checksums, viewer denied |
| GET | /risks/{id}/history | Version-descending change events, actors/rationales/before/after |

Paginated endpoints default 50, maximum 100, offset ≤1,000,000. Risk codes use uppercase letters/digits/_/-, max 40. Descriptions/rationales ≤4000, title ≤200, process ≤160. Evidence targets must match kind exactly: note has no external ID, control has violation_id, audit has evidence_id, anomaly has anomaly_run_id and invoice_id. At most 1000 evidence links and 100 mapped control versions per risk. Unknown JSON fields reject; floats/bools cannot substitute for rating integers or decimal strings. Different source/model signals never auto-adjust scores.

## Illustrative workflow after runtime prerequisites

1. Admin GETs the template, reviews it and POSTs configuration to /risk-policies; retain its returned id/version. Defaults are not management approval.
2. Analyst POSTs /risks with a ready synthetic dataset, own department/owner UUID, category from that policy, title/description/process/root cause, mitigation text (may be empty initially), review_date, policy_id, appetite_limit (or null), code and rationale. Return version starts at 1.
3. Link a note or scoped signal, and map relevant controls. Use the returned current version each time. Supporting evidence is preserved; linking invalidates assessment freshness.
4. POST assessment, for example likelihood=5, financial_impact=5, operational_impact=2, effectiveness="0.8000". With relevant controls/evidence this computes inherent=25 and residual=5.0000 under the example methodology. Currency/amount are optional as a pair, not implied losses.
5. An independent auditor reviews the exact current assessment, then accepts only when within appetite, or the owner escalates/mitigates/reassesses. Closure requires accepted/mitigating status and a reviewed current within-appetite assessment/evidence.
6. Read /history and /assessments; filter heatmap/trends by explicit historical times. Unassessed/stale and legacy coverage remain visible, never invented zero ratings.

This is a documented HTTP workflow, not a claim it ran. Use actual IDs and trusted authentication when available; no default password, bootstrap bypass, raw SQL endpoint or test-only auth header is provided.

## Development commands

```bash
uv pip install --python .venv/bin/python '.[dev]'
.venv/bin/python -m pytest tests/erm -q
.venv/bin/python -m pytest tests/backend -q
.venv/bin/python -m compileall -q backend tests
ruff check backend tests
ruff format --check backend tests

# Requires working Docker/PostgreSQL/backend installation.
docker compose run --rm migrate
# Disposable database tests only; needs the configured test profile/bootstrap credentials.
docker compose --profile test run --rm database-tests
```

Readiness expects 0008. Migration adds three tables and extends existing risk register/assessment fields without altering source financial records. Existing legacy fields/history remain, new context/scoring fields are nullable and stale until explicitly adopted. It does not fabricate policy assignments, creators, effectiveness or past events. Runtime UPDATE/DELETE is revoked for policies, assessment history, change events, evidence links and existing control mappings. Register rows remain mutable with application locks/audit; a compromised runtime DB role is not prevented from modifying register state directly. Real grant/concurrency tests remain open.

Destructive downgrade to 0007 drops the new history/links/policies and scoring/context columns while retaining old register/assessment core rows; a re-upgrade cannot recover dropped history and marks those records legacy/stale. Only the disposable migration test may do this. Back up/restore evidence and use forward fixes for any retained environment. No reset/downgrade or actual migration was executed here.
