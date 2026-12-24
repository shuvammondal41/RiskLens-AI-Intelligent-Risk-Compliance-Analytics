# AI governance verification — 2026-12-14

Implemented source: Govern/Map/Measure/Manage module, registry/card/approval/issue/monitoring APIs, three additive tables in 0012, scoped inference gate, pure lifecycle/PSI calculations, shifted-feature CLI, original card template and documentation. No backend database, enrollment, approval, model retraining, MLflow server or provider call was executed. See [AI_GOVERNANCE.md](evaluation/AI_GOVERNANCE.md) for methodology and limits.

## Executed checks

```bash
.venv/bin/python -m pytest tests/model_governance tests/security tests/audit tests/erm tests/ml tests/governance tests/controls tests/data_generation tests/rag tests/test_schema_source.py tests/test_env_setup.py -q
ruff check backend tests/backend data_generation tests/data_generation tests/controls tests/governance ml tests/ml tests/erm tests/audit rag tests/rag tests/security tests/model_governance infra/create_env.py tests/test_env_setup.py tests/test_schema_source.py
ruff format --check backend tests/backend data_generation tests/data_generation tests/controls tests/governance ml tests/ml tests/erm tests/audit rag tests/rag tests/security tests/model_governance infra/create_env.py tests/test_env_setup.py tests/test_schema_source.py
.venv/bin/python -m compileall -q backend ml tests/model_governance tests/backend
.venv/bin/python -m mypy
.venv/bin/python -m pytest -m 'not integration'
git diff --check
.venv/bin/python -m ml.governance_demo --seed 42 --rows 2000 --output-dir reports/generated/ai-governance-drift-v1-final
```

Actual selected regression: **753 passed, five skipped, 2.26 s**; 64 pure governance cases cover all permitted transitions, invalid/terminal transitions, independent review, invalid policy/card, missing/stale evaluation evidence, scoring eligibility, issue actions, PSI formula/bins/missingness/constants, deterministic exports and route permissions. Existing route-policy parametrizations additionally cover the thirteen new routes. An initial collection failure from duplicate test basenames was fixed by adding the new test package; the passing result is the subsequent run.

Ruff used cached 0.16.4; requested scope lint passed. Syntax and whitespace passed. Mypy exited 1: module missing. Full nonintegration PyTest exited 4 while importing backend conftest: FastAPI missing. Previous dependency installation failed DNS; this phase did not repeat that installation or claim a resolved backend lock. Docker/psql are unavailable. Backend/API tests and the real PostgreSQL empty-upgrade/rollback/reupgrade/grants test are **authored, unexecuted**, including model approval evidence, stale/cross-department access and commit-failure rollback cases. Source metadata counts are not SQL introspection.

## Retained demonstration

`reports/generated/ai-governance-drift-v1-final/report.json` records Python/NumPy versions, seed, source SHA-256, CSV hashes, bin cuts/counts, threshold, missingness, execution time and explicit lack of model-performance measurement. Its three CSVs each contain 2,000 **feature observations**, not ledger transactions. The preceding `ai-governance-drift-v1` artifact remains historical; final additionally records environment metadata.

| Feature | Stable PSI | Shifted PSI |
| --- | ---: | ---: |
| approval_duration_hours | 0.014433271527846929 | 3.633899076932293 |
| log_amount | 0.032071535282086526 | 3.419854636903975 |

Both shifted features flagged at 0.25; neither stable feature flagged. Shifted duration has 200/2,000 missing observations. Total generation/comparison/export hashing time **0.026652957996702753 seconds**. Model performance degradation, production drift rates, approved model count and API/DB latency are **Not measured**. No assertions about real-world model failure or statistical significance follow.

## Remaining gates

Execute clean 0012 migration, mapper/metadata parity and empty rollback/reupgrade; test populated-history downgrade refusal and runtime grants using PostgreSQL. Exercise signed-session object/role isolation, ownership changes, evaluator/monitor independence, concurrent approval/retirement/scoring and failed-event rollback. Validate trusted artifact evaluation provenance, actual ML/SHAP/MLflow execution, delayed-label performance monitoring, larger seasonally appropriate references, source/data quality, cost/rate/concurrency budgets and dependency/security scans. The application is framework-inspired, not formally certified or audited for regulatory compliance.

Environment qualification: measured demo uses **Python 3.12.13 / NumPy 2.5.4**, as retained in report.json. Cached NumPy differs from the declared 2.2.6 project pin; clean pinned-environment reproduction remains a gate. No dependency pin was changed to fit the result.

Final static checks passed after the operator documentation/source cleanup: **167 files already formatted**; Ruff lint, compileall and `git diff --check` passed. Focused governance/schema recheck: **65 passed in 0.20 s**. The real database test source now also covers populated-history downgrade refusal; it remains unexecuted locally.
