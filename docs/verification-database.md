# Database implementation verification

Date: 2026-12-10. Schema source exists; PostgreSQL acceptance remains **unverified**. No commit or production migration was executed. Phase 1 environment blockers remain present.

## Implemented source

- 40 typed SQLAlchemy tables across six domains, loaded through app.models.
- Frozen 0002 schema migration and 0003 role seed; 0001 unchanged. Readiness/prior tests now use revision 0003.
- 116 FK relationships/ORM associations, 127 explicit indexes, 66 unique constraints, 89 CHECKs and 40 UUID PKs in source. Alembic's ledger and implicit indexes excluded.
- NUMERIC/Decimal, scope-qualified FKs, source history/junctions, snapshot guards, append-only grants, independent review and vector metadata/ACLs.
- Scoped invoice repository and native session transactions, model/integrity/migration tests, and an opt-in disposable-database test task.
- DATABASE_SCHEMA.md, DATA_DICTIONARY.md and docs/database-er.mmd document the source design.

## Actual results

| Command/check | Result |
| --- | --- |
| `UV_CACHE_DIR=/private/tmp/risklens-uv-cache UV_HTTP_TIMEOUT=5 uv pip install --python .venv/bin/python '.[dev]'` | Exit 2: PyPI DNS/connection failure; backend dependencies not installed |
| `.venv/bin/python tests/test_schema_source.py` | Exit 0: AST/DDL/dictionary inventories match 40 tables, 116 FKs and 127 explicit indexes; creation order, constraint-name lengths and function block terminators checked. This is not SQL parsing, ORM configuration or a DB test |
| Cached Ruff 0.16.4 `check backend tests/backend tests/test_schema_source.py` | Exit 0 after import/format/line-length fixes |
| Cached Ruff `format --check backend tests/backend tests/test_schema_source.py` | Exit 0, 39 files formatted at this checkpoint |
| `.venv/bin/python -m compileall -q backend tests/backend tests/test_schema_source.py` | Exit 0; Python 3.12 syntax only |
| Ruby YAML load of docker-compose.yml | Exit 0; test profile and YAML parsed, not Compose validation |
| `.venv/bin/python -m pytest` | Exit 1: No module named pytest; no model/migration/integrity tests ran |
| `.venv/bin/python -m alembic upgrade head` | Exit 1: No module named alembic; no migration applied |
| `.venv/bin/python -m mypy` | Exit 1: No module named mypy; backend type checking unavailable |
| `docker compose --profile test run --rm database-tests` | Exit 127: docker not found; no container/database/rollback test ran |

Source review corrected missing PL/pgSQL END semicolons before final checks. Source checks cannot establish that PostgreSQL accepts the migration. Backend resolution, mapper configuration, live schema parity, grants/triggers, Decimal round trips and rollback require the actual suite. No newly written test was counted as passing PyTest; six historical frontend tests remain phase 1 evidence only.

Final command outputs/exit codes are retained locally in ignored reports/generated/database-checks.json. Model-only and integration-only PyTest invocations each also exited 1 because pytest is absent. Documentation validation passed for 18 Markdown files and 40 local links; the ER inventory has 116 edges. Existing sibling Git working trees remained clean; .env and generated verification output remain ignored. No credential values were printed, and no commit was created. These source/log checks are not a full secret scan or security assessment.

## Acceptance gates

| Criterion | Status |
| --- | --- |
| Tables/relationships/indexes/types implemented and documented | Source complete; inventory checked |
| Clean migration succeeds | Not verified |
| Financial Decimal round trips | Not verified; tests written |
| DB integrity suite passes | Not verified; tests written |
| Rollback/re-upgrade | Not verified; disposable-DB test written |

Next: restore PyPI access and Docker/PostgreSQL, resolve the backend lock, execute the documented profile and retain real results before accepting the schema. Auth, generation, controls, ML and RAG behavior remain outside this step.
