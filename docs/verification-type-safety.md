# Backend type-safety maintenance — 2026-12-13

The reported CI failure was **79 mypy errors across 19 files**, including indexing `dict[str, Any] | None` in control exposure. This count is user-supplied CI evidence, not a locally reproduced diagnostic count. Cleanup's missing DB_PASSWORD occurred after static checks had failed; it is not the cause of the type-check failure. Local HEAD before this change is `12e90de`; the supplied failure points to `8cf36ae`.

## Changes

- Add a mandatory snapshot lookup that checks None and raises a safe ValueError for corrupt required references. Optional purchase-order/control evidence lookup remains optional. Exposure and approval checks use the mandatory lookup for allocated invoices; missing source data cannot publish invented zero/partial totals or a confirmed violation. Six new regression cases cover missing targets/allocations and four affected approval controls.
- Type grouping, approvals, Decimal accumulators and exposure containers explicitly; separate duplicate-invoice, split-order and bank-match variables so branch-local types do not conflict. Resolve optional lookups once before accessing them.
- Give governance counters/dimension summaries TypedDict schemas with literal counter keys and Decimal summation; narrow nullable risk-analytics assessments without reassigning the earlier non-null loop variable.
- Complete identity API return annotations and settings self-return annotation; guard nullable login counters, user/role lookups and seed output paths. Reject missing audit department context explicitly. Use RunStatus members for ORM status assignments.
- Increment control definition version to **2** because the existing immutable-definition contract includes implementation source hashes. New definitions do not overwrite version-1 results. Old queued implementations remain subject to the existing version/hash refusal; re-enqueue against the current catalog. Original retained evaluation reports are historical version-1 evidence and were not regenerated.
- Cleanup runs only after credential setup succeeds, while still running after partial Compose startup failures. No generated credential or .env was read/changed.
- Correct formatting in migration 0010 only: AST comparison before/after proves identical code/SQL literal values. Revisions 0001–0009 are untouched. No schema/DDL behavior or migration revision changed.

Strict mypy settings remain enabled. No new type-ignore, cast or project-wide exclusion was added.

## Actual verification

Available Python regression command:

```bash
.venv/bin/python -m pytest tests/security tests/audit tests/erm tests/ml tests/governance tests/controls tests/data_generation tests/test_schema_source.py tests/test_env_setup.py -q
```

**589 passed, four skipped in 2.04 s** after the final code changes. Skips remain real Faker, two optional scale cases and unavailable ML candidate/SHAP smoke. The earlier focused controls/governance/ERM/security run passed 457 cases / one skip. These commands exclude the unavailable backend HTTP/SQL suite. Source schema remains 55 tables / 158 FKs / 171 explicit indexes.

Ruff check passed over backend/tests/data_generation/ml/infra. Ruff format check passed for all **132 files** in those paths after detecting and fixing the 0010 formatting issue. Compileall and whitespace checks passed. No frontend change/build or database action was needed.

**Mypy is not verified:** `.venv/bin/python -m mypy` exited 1, module absent. `uv pip install --python .venv/bin/python '.[dev,data]' --cache-dir /private/tmp/risklens-typefix-uv` exited 2 with a PyPI DNS failure. The actual CI `pytest -m 'not integration'` command exited 4 while importing conftest because FastAPI is absent. `gh run list` could not connect to api.github.com; the linked GitHub page/browser host was also inaccessible. The complete CI error block has been requested to match all reported diagnostics. No reduction from 79 to zero, passing full foundation step, successful remote CI rerun or complete resolution of all 19 files is claimed.

Next: obtain the full mypy log or restore a dependency-capable environment, fix any remaining diagnostics, and rerun the unchanged strict mypy and complete foundation commands. Infrastructure cleanup improvement must not be mistaken for type-check acceptance.
