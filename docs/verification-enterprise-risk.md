# Enterprise risk verification — 2026-12-13

**Source implementation and pure-domain verification; no PostgreSQL/authenticated HTTP acceptance.** Original illustrative risk scoring is not an official PwC methodology or a certified ISO/COSO implementation. See [methodology](audit/RISK_METHODOLOGY.md), [API workflow](enterprise-risk.md), and [metrics ledger](../PROJECT_METRICS.md).

## Executed checks

Environment: existing project Python 3.12.13 and PyTest 9.1.1 on macOS arm64. No new dependency was installed. The risk domain/analytics checks use standard-library Decimal/dates, not Scikit-learn or a database substitute.

```bash
.venv/bin/python -m pytest tests/erm tests/ml tests/governance tests/controls tests/data_generation tests/test_schema_source.py tests/test_env_setup.py -q
```

Final exit 0: **361 passed, 4 skipped in 0.88 s**, including **109 ERM cases**. Skips remain the real-Faker case, two opt-in scale checks and unavailable ML-candidate/SHAP smoke. This is the selected available suite, not the complete backend suite. Earlier standalone ERM run passed 101 cases; eight malformed-policy-container regressions were subsequently added. Those exposed two AttributeError paths, which were corrected with explicit container validation; all eight pass in the final selected run.

Coverage: all 25 likelihood/impact cells at 0/.5/1 effectiveness (75 scored combinations), exact example 25×(1−.8)=5.0000, four-place residual arithmetic, impact=max(financial,operational), finite/nonnegative/precision boundaries, inclusive appetite/category/risk overrides, severity threshold ties, strict ratings, malformed policy containers, preserved optional money/currency, invalid/missing inputs, owner/admin mutations, independent review after role changes, stale/overdue/missing evidence, acceptance/closure limits, mitigation/escalation/reopen, exact evidence targets and scoped flagged anomaly snapshots. Analytics check as-of exclusion, all 25 cells, stale/closed/empty states, latest-per-risk counting, null means, mixed policies and UTC month boundaries.

Financial precision fixtures include 0.0001 and 9999999999999999.9999, and Decimal 0.1+0.2=0.3. These are **Python** checks; actual NUMERIC storage/round trips have not run. No operational risk records, source transactions or persisted assessment counts were measured. Pure fixture scores do not establish commercial accuracy or control effectiveness.

```bash
ruff check backend ml tests data_generation infra
ruff format --check backend ml tests data_generation infra
.venv/bin/python -m compileall -q backend ml data_generation tests infra
.venv/bin/python tests/test_schema_source.py
```

Ruff ran using the existing cached 0.16.4 binary: check passed, format reported 109 files already formatted; syntax passed. Source schema inventory passed: **49 tables / 145 FK constraints / 145 view-only associations / 157 explicit indexes / 74 uniques / 122 checks**. Models, migration ledger, dictionary and Mermaid edge counts agree. This is not actual PostgreSQL introspection or mapper configuration. Nineteen ERM method/path definitions are source inventory, not passing OpenAPI/HTTP business endpoints.

`git diff --check` passed. Local Markdown link/fence and retained hash checks are recorded in reports/generated/erm-checks.json. No frontend code changed and no frontend checks were rerun. Secret/dependency scans, CI and deployment checks did not run. No credentials were added or real .env read/changed.

## Actual blockers

```bash
uv pip install --python .venv/bin/python '.[dev]' --cache-dir /private/tmp/risklens-erm-uv-cache
```

Exit 2: could not resolve pypi.org while fetching Alembic; no package installed. Backend dependencies remain unavailable.

`.venv/bin/python -m pytest tests/backend -q`: exit 4 while importing conftest, fastapi missing; no backend test executed. `.venv/bin/python -m mypy`: exit 1, mypy missing. Docker and psql executables remain unavailable.

Defined but unexecuted tests include risk route identity-header denial, viewer policy denial, cross-department hiding, stale version conflicts, exact transport/evidence validation, existing development CORS PUT assertion, and a disposable PostgreSQL workflow with NUMERIC precision, immutable history, runtime grants, downgrade/reupgrade preservation. The live workflow, migration application, mapper compatibility, safe transaction rollback/audit failure, concurrent writes/reviews and snapshot-consistent analytics still require actual PostgreSQL and authenticated HTTP tests. A test file is not a passing test.

## Source/data handling

Migration 0008 is additive: three tables, 13 FKs, 14 indexes, five uniques and 15 checks beyond 0007. Existing risk fields remain; new legacy context stays unknown/NULL and stale until explicit adoption. No migration, reset, downgrade, source regeneration, database write or model promotion ran in this slice. Frozen 0001–0007 files were preserved. The disposable rollback is destructive only to new ERM history/context; retained environments require forward fixes and backup/restore.

Ignored retained evidence: reports/generated/erm-source-verified/ (exact source/config/test snapshots and SHA-256 manifest) and reports/generated/erm-checks.json (commands/results/environment/blockers). No production timing, financial savings, deployed risk count, official scoring methodology or compliance guarantee is claimed.
