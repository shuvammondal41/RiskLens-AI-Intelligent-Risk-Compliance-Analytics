# Copilot evaluation verification — 2026-12-14

Scope: pure-Python sealed benchmark and scoring/export framework. No application database, migration, credentials, external model call or production retriever change. See [RAG_EVALUATION.md](evaluation/RAG_EVALUATION.md) for methodology and measured values.

## Executed commands

From repository root with Python 3.12.13:

```bash
PYTHONPATH=backend .venv/bin/python -m rag.evaluate --split development --ks 1,3,6 --repeats 3 --warmups 1 --output-dir reports/generated/rag-benchmark-v1-development
PYTHONPATH=backend .venv/bin/python -m rag.evaluate --split final --ks 1,3,6 --repeats 3 --warmups 1 --output-dir reports/generated/rag-benchmark-v1-final
.venv/bin/python -m pytest tests/security tests/audit tests/erm tests/ml tests/governance tests/controls tests/data_generation tests/rag tests/test_schema_source.py tests/test_env_setup.py -q
.venv/bin/python -m pytest tests/rag/test_benchmark_evaluation.py -q
ruff check backend rag tests data_generation ml infra
ruff format --check backend rag tests data_generation ml infra
.venv/bin/python -m compileall -q rag tests/rag
git diff --check
```

Both CLI evaluations exited zero and produced all six artifacts. Full selected suite: **675 passed, five skipped in 2.33 s**; subsequent focused check: **22 passed in 0.12 s**. Ruff check passed; format check reported **153 files already formatted**. Syntax and whitespace checks passed. Ruff used the locally cached 0.16.4 executable, not an installed project command. The selected suite uses available pure domain/file tests and does not stand in for tests/backend.

Final report identity `25c6d9a63812b6963e041a1b839f7ee6152cd4cbc97a5a648bdde1caad319650`; protocol SHA-256 `d0bd82104f5a14769d566dae0c5bdb8c777b62e48f12d5fc2f39425136f51365`. All nine recorded runtime/evaluator source hashes matched current files after evaluation. The export manifest verifies report JSON/CSV/Markdown, generation inputs and review template. Development evidence has its own earlier code identity, preceding report refinements.

## Limits and follow-up

No external evaluation opt-in/model configuration was available; no provider was invoked. Key presence alone is not authorization/configuration, and no key value was accessed. Generated-answer correctness, completeness, groundedness and overall appropriate abstention remain null. The 96 final latency samples measure local warm mixed-workload helpers only. One of two prompt attacks bypassed the input guard. Retrieval/citation relevance errors are retained. Final inspection precludes tuning against these final questions.

FastAPI/SQLAlchemy/pypdf/mypy and Docker/PostgreSQL runtime acceptance were already blocked in the local environment; this phase does not claim their tests passed or repeat failed dependency installation. Existing real-PDF/integration skips remain explicit. Next: restore the complete backend environment and type checks; improve guards/retrieval on development cases; evaluate new final questions, then execute an authorized provider run with independent human review and real end-to-end timing.
