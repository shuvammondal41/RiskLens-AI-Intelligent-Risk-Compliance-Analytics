# ML development and inference commands

Read [model card](evaluation/MODEL_CARD.md) and [actual evaluation](evaluation/ML_MODEL_EVALUATION.md) first. Commands below are intended workflows; executed commands/status are listed in the evaluation report. Generated financial/model/report artifacts are ignored, never commit them.

```bash
# Requires working package access. New scientific pin set is not resolved/locked here.
uv pip install --python .venv/bin/python '.[dev,data,ml,tracking]'

# Use an existing, complete, checksum-verified synthetic CSV artifact; no regeneration required.
PYTHONPATH=backend .venv/bin/python -m ml.pipeline \
  data/processed/controlled-names-12cd4b0f-60d5-5d8b-9fb8-e0b677b78b46 \
  --output reports/generated/ml-models/my-run \
  --train-end 2025-08-31 --validation-end 2025-10-31 --seed 42 \
  --mlflow-uri file:./mlruns

# Explicit baseline-only research run; use another output directory.
PYTHONPATH=backend .venv/bin/python -m ml.pipeline \
  data/processed/controlled-names-12cd4b0f-60d5-5d8b-9fb8-e0b677b78b46 \
  --output reports/generated/ml-models/baseline-run --baseline-only

.venv/bin/python -m pytest tests/ml -q
.venv/bin/python -m pytest tests/backend -q
.venv/bin/python -m compileall -q backend ml tests

# Requires Docker, real PostgreSQL and installed backend dependencies.
docker compose run --rm migrate
```

Add `--department <actual-department-uuid>` for a department-scoped bundle suitable for the current independent-review policy. Default maturity is 30 days; the CLI deliberately does not provide a switch to remove it. Tests with small original fixtures explicitly use zero maturity to test mechanics, not financial performance. Source snapshots and labels are read only offline; the normal generator still requires real Faker. The run refuses incomplete/hash-mismatched datasets and existing output directories. Missing ML/tracking dependencies retain valid baseline research evidence and return exit 2; they never produce candidate metrics.

The new optional ML group uses scikit-learn 1.7.2, XGBoost 3.0.5, SHAP .49.1, joblib 1.5.2 and SciPy 1.15.3. NumPy's declared data pin is now 2.2.6 to fit this conservative scientific stack; this changes no installed environment or historical artifact. Actual baseline execution still used cached NumPy 2.5.4/Pandas 3.1.1. Full installation, transitive lock, SHAP/XGBoost compatibility, Linux packaging and pinned-environment results must be verified before promotion. Do not relabel the retained baseline as pinned-stack evidence.

## Trusted local registry workflow

`ML_ARTIFACT_ROOT` defaults to reports/generated/ml-models. The API never accepts an artifact path. After installing dependencies, migrating, loading the exact synthetic training snapshot, and completing independent review:

```bash
# Print the checksum locally; no credentials in arguments.
shasum -a 256 reports/generated/ml-models/my-run/manifest.json

PYTHONPATH=backend .venv/bin/python -m app.modules.intelligence.anomalies.register register \
  --actor <existing-analyst-uuid> --key my-run --algorithm baseline \
  --confirm-sha256 <manifest-sha256>

# Enroll the version and obtain independent approval through /api/v1/model-governance.
# Direct legacy approve/retire commands are disabled; see AI_GOVERNANCE.md.

# Drain the same PostgreSQL-backed queue; no Redis/Kafka required.
PYTHONPATH=backend .venv/bin/python -m app.modules.intelligence.anomalies.service
```

Registration stores evaluation/split metadata in existing registry tables and status=registered; it never promotes automatically. Required explanations and exact ready training snapshot checksum are checked. Registration remains a trusted local operator workflow. Model enrollment, submit/approve, deprecate and retire now use the authenticated governance API with expected revisions, independent review and required evaluation/drift/card evidence. Unenrolled or overdue versions cannot infer. Choose a separately governed approved version explicitly for fallback. These SQL/HTTP workflows have not executed locally; see [AI governance](evaluation/AI_GOVERNANCE.md). Container inference requires a read-only operator artifact mount and the optional scientific dependencies; the existing base backend image only supports baseline inference dependencies. No container build was run.

## Source API contract

All paths prefix `/api/v1/anomalies`; currently deny by default without trusted identity middleware. HTTP execution, queue concurrency, SQL grants and rollback remain unverified.

| Method | Path | Contract |
| --- | --- | --- |
| POST | /score | dataset_id, model_version_id, invoice_id, explanations (default true); 202 durable request |
| POST | /batch | dataset_id, model_version_id, invoice_ids (1–1000), explanations (default false, max 20 with explanations); 202 |
| GET | /runs/{run_id} | Scoped status/result, pinned version, latest review disposition per invoice |
| GET | /runs/{run_id}/explanations | Scoped original attributions; viewer denied; null when not requested/unavailable |
| GET | /models/{version_id}/evaluation | Admin/auditor, approved and scoped version; persisted aggregate evaluation |
| POST | /runs/{run_id}/invoices/{invoice_id}/reviews | Independent auditor; flagged invoice only; decision/rationale/previous_review_id |
| GET | /runs/{run_id}/invoices/{invoice_id}/reviews | Scoped latest 100 immutable review events |

Use explicit source UUIDs after the validation cutoff; earlier invoices are rejected to protect novelty inference and trained/validation separation. The service reconstructs historical context internally, never accepts label/features from HTTP, and rechecks scope at execution. Repeating an unchanged request returns the same run (including terminal failure); no hidden retraining/retry/promotion. Create a corrected source/model version when context changes. No frontend anomaly screen, operational fraud decision, automatic payment action or retraining scheduler is introduced. Revision 0012 adds an explicit canonical-window drift API; live runtime acceptance remains open.
