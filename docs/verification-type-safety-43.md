# Reported 43-error mypy maintenance — 2026-12-14

Input evidence: user-provided CI diagnostics, **43 errors in 15 files**, checking 68 source files. Ruff passed in that CI run. This record distinguishes implemented fixes from an unexecuted successful mypy run.

## Changes

| Reported area | Source correction |
| --- | --- |
| Control registry / evaluation | Explicit six-element row tuple type with parameter dictionaries; typed invoice projection maps and prediction sets. |
| Policy / governance parsing | Variable-length `tuple[Page, ...]` and `list[list[str]]` workbook grid. |
| Audit sample | Parameterized dictionaries and a typed operational snapshot, preserving dates/decimal strings. |
| ML labels / features | Typed recipe/group maps, Decimal history aggregates, datetime queues, separate group iterator/list names. |
| ML training / inference imports | Typed maturity-date map and heterogeneous estimator collection; targeted untyped-library boundaries for shap, joblib, sklearn.ensemble and sklearn.neighbors. |
| Identity seeding / settings | Explicit SecretStr for LoginRequest; Pydantic mypy plugin understands environment-loaded BaseSettings fields. Removed three obsolete Settings call-argument suppressions. |
| Risk evidence | Explicit missing control-run rejection and distinct control/anomaly ORM variables; missing anomaly-run rejection retained. |
| Audit evidence download | Reuse the authorized non-null finding returned by the scope check, rather than performing another nullable lookup. |
| Model registration / anomaly API | Optional model-version lookup annotation, ModelStatus enum assignments and typed latest-review map. |

Strict mypy remains enabled. Only the four named untyped scientific import boundaries gain targeted overrides; no global ignore, disabled error code, skipped application module or default database credential is added. Pydantic constructor typing remains enabled with `init_typed = true`. See [Pydantic's plugin documentation](https://docs.pydantic.dev/latest/integrations/mypy/).

Control definition version advances **2 → 3** because the existing persistence contract hashes registry source, including annotations. No control rule/threshold or SQL schema changed. Old definitions/results remain immutable; queued version-2 runs require their matching old worker or explicit operator resubmission under version 3, not silent relabeling. No database/queue was accessed here.

## Actual verification

All commands ran from the repository root with the existing Python 3.12.13 environment. Ruff used the locally cached 0.16.4 executable.

```bash
ruff check backend tests/backend data_generation tests/data_generation tests/controls tests/governance ml tests/ml tests/erm tests/audit rag tests/rag tests/security infra/create_env.py tests/test_env_setup.py tests/test_schema_source.py
ruff format --check backend tests/backend data_generation tests/data_generation tests/controls tests/governance ml tests/ml tests/erm tests/audit rag tests/rag tests/security infra/create_env.py tests/test_env_setup.py tests/test_schema_source.py
.venv/bin/python -m mypy
.venv/bin/python -m pytest -m 'not integration'
.venv/bin/python -m pytest tests/security tests/audit tests/erm tests/ml tests/governance tests/controls tests/data_generation tests/rag tests/test_schema_source.py tests/test_env_setup.py -q
.venv/bin/python -m compileall -q backend rag ml tests
git diff --check
```

| Check | Actual result |
| --- | --- |
| Exact requested Ruff scope | Passed |
| Format check | Passed; 153 files already formatted, including pending benchmark files |
| Available selected regression suite | **676 passed / five skipped in 2.31 s** |
| Syntax / whitespace | Passed |
| Mypy | Exit 1: `No module named mypy`; **no successful type-check result** |
| Full nonintegration tests | Exit 4 during conftest loading: `No module named fastapi` |
| `uv pip install --python .venv/bin/python --cache-dir /private/tmp/risklens-typecheck-uv-cache '.[dev]'` | Exit 2; PyPI FastAPI lookup failed DNS after retries |

Added two backend missing-evidence-run regression cases (control/anomaly); they are **authored but not executed**, because backend conftest cannot load. A new mocked PDF-worker multi-page provenance test passed within the available suite; it does not prove real PDF extraction. Existing feature/history/chronology, sample audit workflow and control rule tests passed in that suite. Full model fitting/SHAP and database/API tests remain unverified where dependencies are missing.

The previously measured RAG benchmark artifacts remain historical. The policy parser's annotation changed after that run; do not claim its code identity equals the current working tree or rerun/tune the consumed final set. Original corpus, question/protocol seals, ranking, answer and security helpers are preserved.

Next gate: install `.[dev,data,ml,tracking]` in a network-enabled clean environment and rerun `mypy` plus `pytest -m 'not integration'`, then the existing PostgreSQL/container gates. This patch addresses the supplied diagnostics in source; **it does not establish zero remaining mypy errors or green CI**. Earlier verification entries remain historical.
