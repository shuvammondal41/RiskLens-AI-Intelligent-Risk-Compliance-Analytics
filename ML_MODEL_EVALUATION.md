# ML model evaluation — 2026-12-10

**Partial execution, not full ML acceptance.** Feature generation, group/chronological splits, simulated label maturation, train-only preprocessing and the amount baseline ran on the unchanged retained synthetic 100,000-invoice artifact. Isolation Forest, novelty LOF, XGBoost, SHAP and MLflow have no measured results because their dependencies could not be installed. No model is approved or deployed. See [model card](MODEL_CARD.md) and [commands/API contract](docs/ml-development.md).

## Data, splits and methodology

Dataset `12cd4b0f-60d5-5d8b-9fb8-e0b677b78b46`, seed 42; generator 1.0.1 with explicitly stubbed synthetic display names and real financial NumPy/Pandas generation. Full real-Faker execution remains unverified. Input CSVs and isolated labels were checked against the retained source manifest, never regenerated or optimized for model performance. Operational checksum used by the reader: `cfb893c8e84c90ea7041f1fec893d1b10d92f27591af7c03644c09e5af2e849d`. Labels checksum: `18173035b8d0753a596d7afdec791641fd19c5f09c4e98bfb05a9729fc6de97e`.

Invoice-arrival effective-event-time replay is not proof of ERP ingestion-time availability. Labels are incomplete recipe references, not adjudicated fraud. The 30-day simulated label delay and actual linked payment/invoice-approval dates embargo late outcomes; actual human annotation availability is absent. Refer to MODEL_CARD.md for this material limitation.

Train boundary 2025-08-31; validation boundary 2025-10-31; observation end 2025-12-31. Duplicate vendor/invoice obligations and connected recipe groups crossing splits are purged from later partitions: 809 invoices. Another 25,458 records lack mature outcomes at their boundary. Total excluded: 26,267. Keep these exclusions visible; do not call the eligible cohort a 100k test set. Historical observable events may roll forward without updating any learned transformation or consulting labels. No vendor-disjoint generalization claim.

| Partition | Records | Recipe positives | Prevalence |
| --- | ---: | ---: | ---: |
| test | 10,221 | 347 | 3.3950% |
| train | 53,530 | 2,761 | 5.1579% |
| validation | 9,982 | 334 | 3.3460% |

Target projection includes invoice/vendor/PO/payment/invoice-approval recipes. Unsupported direct label tables: vendor_bank_account_history; corresponding invoice/payment companion labels may still apply. Absence of a label is provisional negative evidence, so FP/FN are relative to the recipe reference only.

Seventeen features, train-median imputation/IQR scaling and a simple scaled log-amount baseline. Threshold 0.965821866690246 maximizes validation F1 (ties highest threshold). Validation F1 0.167053. Parameters and threshold policy were fixed before this holdout evaluation. The final cohort reflects a leakage/maturation correction after a preliminary run, not threshold selection against test outcomes. Preliminary/earlier artifacts are retained; final-run also includes the department train/serve parity correction. Results below refer only to final-run.

## Frozen holdout comparison

| Model | Precision | Recall | F1 | PR-AUC (average precision) | ROC-AUC | False-positive rate | Status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Amount baseline | 0.122967 | 0.348703 | 0.181818 | 0.152137 | 0.631310 | 0.087401 | Executed |
| Isolation Forest | Not measured | Not measured | Not measured | Not measured | Not measured | Not measured | Dependency blocked |
| LOF novelty=True | Not measured | Not measured | Not measured | Not measured | Not measured | Not measured | Dependency blocked |
| XGBoost weighted classifier | Not measured | Not measured | Not measured | Not measured | Not measured | Not measured | Dependency blocked |

Confusion matrix: TN=9,011, FP=863, FN=226, TP=121. 984 alerts / 10,221 holdout invoices. The baseline misses many recipe positives and creates substantial analyst workload. No uplift or winner is established. AP is stepwise average precision with grouped ties, not trapezoidal PR interpolation. ROC is trapezoidal cumulative rates with grouped ties. Undefined one-class metrics are null; no-prediction precision is zero by documented convention. These are not confirmed financial losses/fraud rates.

## Measured latency and reproducibility

Environment: Python 3.12.13, NumPy 2.5.4, macOS-27.2.1-arm64-arm-64bit; Pandas 3.1.1 installed but not used by feature construction. This cached numeric environment differs from the newly declared NumPy 2.2.6 scientific dependency pin. Full pinned-stack compatibility, transitive lock and Docker are unverified.

- End-to-end research run 10.859767041 s through report preparation, including source verification, history construction, splits, baseline and attempted optional imports. Final evaluation JSON serialization/write is excluded.
- Baseline preprocessing plus scoring: 10,221 rows in 0.000630375000 s; 0.000061674494 ms/row amortized. This cheap numeric baseline is not representative of tree/neighbor models.
- Single-record preprocessing/scoring: 100 calls, p50=0.003166000 ms, p95=0.003756250 ms. No warm-up exclusion or concurrency; not an SLA. Feature history generation, SQL, transport, response serialization and explanation time are excluded. API latency remains Not measured.
- Repeatability checks ran two independent baseline fixture fits and compared manifests/metrics exactly, excluding measured durations. Candidate-fit repeatability and SHAP checks are skipped until their dependencies exist. Artifact file hashes are integrity evidence, not a cryptographic supply-chain attestation.

## Actual commands and outcomes

```bash
uv pip install --python .venv/bin/python scikit-learn xgboost shap joblib mlflow-skinny --cache-dir /private/tmp/risklens-uv-cache
```

Exit 2: PyPI DNS could not resolve; no ML library installed. Scientific pins were subsequently declared for future reproducible installation, not verified resolved.

```bash
.venv/bin/python -m pytest tests/ml tests/governance tests/controls tests/data_generation tests/test_schema_source.py tests/test_env_setup.py -q
```

Exit 0: **252 passed, 4 skipped in 1.01 s**. ML contributes 27 passing cases and one skipped candidate/SHAP smoke case. Other skips are real Faker and two opt-in scale cases. This is the available selected suite, not a passing backend/API/database suite.

```bash
PYTHONPATH=backend .venv/bin/python -m ml.pipeline data/processed/controlled-names-12cd4b0f-60d5-5d8b-9fb8-e0b677b78b46 --output reports/generated/ml-models/final-run --mlflow-uri file:./mlruns
```

Exit **2**: baseline and research artifacts produced; optional dependencies blocked. All three candidates report joblib missing first; scikit-learn/XGBoost/SHAP/MLflow are also absent. No candidate estimator or SHAP explainer ran. Requested MLflow has status blocked_dependency; a JSON report is not an MLflow run.

Ruff check and format checks for backend/ml/tests/data_generation/infra passed; compileall passed. Source-only inventory: 46 tables / 132 FKs / 143 indexes / 69 unique constraints / 107 checks, with full dictionary/ER coverage. No live schema count implied.

`.venv/bin/python -m pytest tests/backend -q` exits 4 at conftest: fastapi missing, no backend tests executed. `.venv/bin/python -m mypy` exits 1: module absent. `command -v docker` and `command -v psql` found neither. Migration upgrade/rollback, mapper/runtime Decimal checks, authenticated APIs, source loading, registration/promotion, queue/review concurrency, grants and scoring worker remain unverified. Frontend was unchanged and not rerun. CI/dependency/secret scans were not run. No credentials were added.

## Retained evidence

Ignored local directory `reports/generated/ml-models/final-run/`, not tracked source. It contains split.json (restricted pseudonymous source IDs), manifest.json (preprocessing/config/lineage), evaluation.json (actual and unavailable results). No candidate binaries exist because they were not trained.

- evaluation.json SHA-256: `a67643a25fb67e962d0db5db2e3f0148a77fcdeec853df01667e41125376f1a8`
- manifest.json SHA-256: `bc91dcfadcdb27bd0e0ab4c0f4bd5ddceb1c0f5749ec595b11bcc942ebbc62f3`
- split.json SHA-256: `139355cca2961a3fe520976849bbeecd84ada91872800ab5b103f33f2dca18d3`
- Feature matrix SHA-256: `138a8cd0ae66e111224f367f2eb1fe0591a9a0ed91a19705651f75d8804483e2`

Source snapshots/check metadata are retained in reports/generated/ml-source-final/ and reports/generated/ml-checks.json. Resolve dependencies and authentication/PostgreSQL gates, rerun the same frozen evaluation policy, and obtain independent domain review before any promotion. Synthetic-data performance gives no guarantee about real-world fraud detection.
