# Compliance Copilot verification — 2026-12-14

Implemented source and actual offline/frontend checks; **live provider/PDF/backend/SQL acceptance remains open**. See [copilot architecture/API/security guide](evaluation/COMPLIANCE_COPILOT.md), [security model](../SECURITY.md) and [metrics](../PROJECT_METRICS.md).

## Actual execution

- Available Python suite: **653 passed / five skipped in 2.83 s**. The new focused RAG suite passed **55 cases / one skip**. These are pure/source/crypto/domain tests, not authenticated backend or SQL tests. The extra skip is real positive PDF extraction because pypdf is absent; previous four skips remain Faker, two opt-in scale cases and unavailable model/SHAP smoke.
- Actual parsing/chunking/lexical retrieval loaded **10 original synthetic TXT policies**, producing **20 in-memory chunks**. The release walkthrough returned `retrieval_only`, original cited excerpts and `external_called=false`; measured **0.0024541669990867376 s**. Database rows inserted: **not measured**, no database used. This tiny run is not an ingestion/SQL/semantic-model performance benchmark.
- **30 original curated offline evaluation questions**: expected-source hit at six **26/27** supported cases; unsupported/attack expectation **3/3**, **zero external calls**, **0.05284275000303751 s**. One bank-verification paraphrase missed the expected onboarding source. The initial report had one unsupported false match (2/3); a general lexical-overlap gate fixed generic-word matches without altering policy documents or question labels. Both initial and final/release reports are retained. This is not model precision, answer factuality, grounded-generation quality or enterprise accuracy.
- Frontend: **14 tests passed in four files**, production build and lint passed. Includes response decoding/offline metadata/untrusted-text handling plus existing authentication/status cases. Tests use mocked fetch; there is no browser/server E2E result.
- Ruff lint and the 150-file format check, compileall, source schema/permission inventory and whitespace checks passed. The final focused RAG/schema/permission run passed 157 cases with one PDF skip. New source counts: **59 tables / 164 FKs and view-only relationships / 178 explicit indexes / 83 unique constraints / 153 checks**, through 0011. Nine new copilot method/path policies. These are source counts, not database introspection.

```bash
.venv/bin/python -m pytest tests/security tests/audit tests/erm tests/ml tests/governance tests/controls tests/data_generation tests/rag tests/test_schema_source.py tests/test_env_setup.py -q
PYTHONPATH=backend .venv/bin/python -m rag.demo --question 'What approval threshold applies to purchase orders above USD 5,000?' --output reports/generated/copilot-offline-demo-release.json
PYTHONPATH=backend .venv/bin/python -m rag.evaluate --output reports/generated/copilot-offline-evaluation-release.json
npm run build --workspace frontend
npm run lint --workspace frontend
npm test --workspace frontend -- --reporter=dot
```

Coverage includes malformed/oversized/path/MIME/control/UTF-8 input, PDF worker failure/protocol/timeout boundaries, exact chunk slices/checksums/pages/overlap, deterministic vectors, lexical weak-match abstention, explicit role/department rules, restricted/outbound approval, instruction/secret rejection, citation invention/tampering, missing condition evidence, malformed provider vectors/models/response contracts, provider failures and separate attempt/response flags. Provider tests use injected transports; they do **not** demonstrate a real API call. Offline answers are source-derived excerpts with limitation messages, not scripted successful policy conclusions.

## Blocked runtime checks

`uv pip install --python .venv/bin/python '.[dev,data]' --cache-dir /private/tmp/risklens-rag-uv` exited **2** with pypi.org DNS failure. The full backend/pypdf dependency environment could not be installed. `.venv/bin/python -m pytest tests/backend/api/test_copilot.py tests/backend/integration/test_copilot.py -q` exited **4** during conftest import: FastAPI absent; no backend copilot test ran. `.venv/bin/python -m mypy` exited **1**: module absent. Docker and psql were not found. Existing type-safety acceptance is not cleared by this work.

Authored backend checks cover spoofed identity, bound SQL ACL/department predicates, no admin conversation bypass, no-key provider selection and revocation redaction before saved text loading. The authored disposable PostgreSQL/HTTP gate uploads a policy, indexes it idempotently, checks actual vector dimensions, asks with a live synthetic user, denies another conversation owner, revokes document access, verifies source denial/history redaction and rejects destructive downgrade. These are **not executed results**. Clean upgrade/rollback/reupgrade/mapper parity, runtime grants (including conversation timestamp-only locking), exact vector SQL, ACL/role-change concurrency, failed-audit rollback and semantic provider calls remain release gates.

No external key was read, no external model/embedding request was made, no user/policy was seeded in PostgreSQL, no migration/reset/deployment ran and no real .env changed. No dependency/secret-history scan or browser E2E ran. Initial cross-suite test collection caught a duplicate basename/package collision; the RAG test module now has a distinct name and the complete available suite passes. Docker ignore rules now include only original data/policies assets while keeping other generated/private data out; Docker builds remain unverified.

## Retained evidence

Ignored local artifacts: reports/generated/copilot-offline-demo-release.json, copilot-offline-evaluation-release.json, earlier initial/final runs, copilot-checks.json and copilot-source-verified/manifest.json. Original policy/question sources are tracked; previous generator/control/ML/audit/security measurements remain unchanged. Provider semantic/answer quality, real PDF extraction/load counts/SQL latency and paid usage remain **Not measured**.
