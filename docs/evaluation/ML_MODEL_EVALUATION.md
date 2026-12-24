# Invoice anomaly evaluation

**Synthetic research, version 1.1.0.** [Reproducible results](../../PROJECT_METRICS.md) · [Selection curves](../release/evidence.json) · [Validation replay](../release/validation-ablation.json) · [Model card](MODEL_CARD.md)

## Prediction boundary

An invoice is scored at the start of its invoice date in UTC. Training ends 31 August 2025, validation ends 31 October and observation ends 31 December. The split excludes 387 members of groups first observed in earlier partitions and 25,928 records outside the maturity window. A label matures after the simulated 30-day delay and linked dated outcomes. Preprocessing fits only training observations. No provider, ID, recipe label, current approval outcome or future payment timestamp enters the feature matrix. Effective dates approximate availability. Real review timestamps and correction histories are absent.

| Partition | Records | Positive invoices |
|---|---:|---:|
| Training | 53,451 | 2,893 |
| Validation | 10,204 | 484 |
| Chronological holdout | 10,030 | 480 |

Unlabelled records have no injected mapped recipe. Some legitimate rule exceptions occur outside the recipe set. The previous evaluation used a different generator and 10,031 mature test rows. Treat both as synthetic research. No independent future period or calibration study exists.

## Why recall was limited

The original model had no direct prior-receipt feature. A validation replay holding the weight ratio and maximum-F1 objective constant changed recall from 47.31% to 52.69% and precision from 82.08% to 91.73% when extending the original 17 features to 22. Receipt-related hits rose from zero to 28 of 28. Coverage of approval-threshold cases fell from 37 to 33 of 37. Neither version found any of 35 weekend or 35 after-hours examples under this objective. Later disbursement behavior is often unobservable at arrival. Continue payment-event controls. Scenario populations can overlap.

## Selection and outcome

Only XGBoost searches the positive-class weight. The candidates are 1, the square root of the training negative/positive ratio and the full ratio. Use the highest validation recall at precision ≥70%, breaking ties by precision and then smaller weight. If no candidate qualifies, use the best validation F1. Score ties remain intact. The 50% and 85% floors are descriptive sensitivity points. See the [measured trade-off table](../../PROJECT_METRICS.md#xgboost-validation-trade-offs). This precision floor is illustrative and cannot guarantee out-of-sample precision.

The selected weight was 17.47598 and threshold 0.681572. Validation precision was 71.93% and recall 54.55%. The holdout produced 266 true positives, 48 false positives, 214 false negatives and 9,502 true negatives. Precision was 84.71%, recall 55.42%, F1 0.6700 and average precision 0.6052. The earlier result was 86.31%, 47.29% and 0.6110. No retuning followed the holdout. Baseline, Isolation Forest and LOF used validation F1 and are reported alongside XGBoost in the ledger.

Local MLflow tracking and explanation samples were generated. SHAP explains the raw tree output. It cannot prove causation or fraud. No trained artifact has production approval.
