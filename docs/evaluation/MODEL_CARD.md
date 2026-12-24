# RiskLens AI invoice anomaly model card

**Research only.** The current [holdout comparison](ML_MODEL_EVALUATION.md) covers the baseline, Isolation Forest, novelty LOF and XGBoost. The December 2026 rerun included SHAP and local MLflow tracking. No artifact has been approved for production.

This independent portfolio uses synthetic financial records and controlled test display names, not client data. Alerts recommend human investigation. Neither labels, probabilities, explanations nor analyst dispositions establish fraud, loss or compliance. Synthetic results cannot establish real-world performance.

## Prediction and label contract

Grain: one invoice at its invoice-date midnight UTC, for USD only. This is retrospective **effective-event-time replay**, not a verified reconstruction of what an ERP actually knew. The generator's created_at/updated_at describe end-of-window export and must never be used as event availability. PO header amounts are assumed known at ordered_at; final historical snapshots do not prove that assumption. No live bitemporal ingestion contract exists yet.

The positive target is any linked injected synthetic recipe; unlabelled means no linked recipe reference, not adjudicated normal. Offline labels project invoice/vendor/PO/payment/approval labels onto invoice obligations. Bank-history labels without a direct supported mapping remain reported as unsupported; their invoice/payment companion labels may still contribute. Expense-only anomalies are outside this invoice task. IDs, scenario names, groups, status fields and ground-truth files never enter model features or operational inference queries.

Labels have no actual annotation-availability timestamp. The benchmark simulates availability after 30 days and after every linked recorded payment/invoice-approval event, whichever is later. Training/validation/test eligibility ends at their respective observation boundaries. This excludes immature cases rather than treating their unknown outcome as a clean negative. Replace the simulated horizon with real label availability before live training. Review delay, missing event history, post-export corrections and unobserved future outcomes remain unknown.

## Features and availability

All history excludes the current invoice and invoices at the same date. Earlier holdout events may update observable history for subsequent holdout invoices, matching rolling online observation; labels and model/preprocessing parameters never update.

| Features | Definition / timing |
| --- | --- |
| log_amount | log1p of absolute current gross amount; derived float only after Decimal validation. Negative amounts lose their sign in this feature; no signed-amount risk interpretation |
| vendor_amount_deviation | Difference from strictly prior vendor mean / max(abs(mean), 1), computed with Decimal |
| vendor_prior_count, vendor_count_30d | All prior invoices and rolling inclusive 30-day window; same-day invoices excluded |
| department_amount_deviation | Current amount relative to strictly earlier same-department mean; one currency |
| vendor_age_days | Invoice midnight minus known onboarding timestamp; future/missing onboarding produces missing value |
| days_since_vendor_invoice | Time since last strictly earlier vendor invoice |
| prior_payment_delay_days | Vendor mean elapsed days from an earlier invoice midnight to its earlier recorded payment; allocations link invoices; repeated payment events remain observable |
| prior_approval_hours | Vendor mean elapsed hours from prior invoice midnight to an earlier approved decision; proxy, not a measured submission-to-approval duration |
| po_relative_difference, missing_po | Current signed invoice minus available PO header / max(abs(PO),1); missing, future or different-currency PO unavailable |
| month_sin, month_cos, invoice_weekday | Calendar at prediction time |
| missing_payment_history, missing_approval_history, missing_vendor_history | Explicit missing-history flags |

Additional v1.1.0 inputs are a prior-day same-vendor amount match, relative absolute header-to-line net variance, absence of a receipt strictly before invoice arrival, other same-requester/vendor orders within 24 hours on either side of placement observed strictly before arrival, and days to contractual due date. Unknown evidence is represented as missing where applicable.

Twenty-two numeric features. Same-day grouping avoids arbitrary UUID order becoming history. Missing values use training medians (zero if a training column is entirely missing), then training IQR scaling, with zero IQR replaced by one. Derived scaled values clip at ±1e6. Ledger values are never modified or summed as floating-point currency. Mixed-currency invoice cohorts are rejected; no implicit exchange rates.

## Model specifications

- Baseline: training-median/IQR-scaled log amount. Its score is not a probability.
- Isolation Forest: 200 trees, max_samples=256, seed 42, one CPU thread; negative score_samples makes larger scores more anomalous. Fit uses all eligible training data, including contaminated examples, without consulting labels.
- LOF: n_neighbors=35, novelty=True, one thread. A seeded uniform sample of at most 10,000 training rows bounds neighbor cost; fit count is reported. Only unseen validation/test rows are scored. Serving rejects invoices at/before the validation cutoff. Known-vendor history is allowed; this is not a cold-vendor guarantee. See [LOF novelty semantics](https://scikit-learn.org/stable/modules/generated/sklearn.neighbors.LocalOutlierFactor.html).
- XGBoost: 200 trees, depth 4, learning_rate=.05, subsample/colsample_bytree=.8, histogram trees, one thread, seed 42. The positive weight candidates are 1, the square root of the training imbalance ratio and the full ratio. predict_proba outputs are uncalibrated classification scores and must not be displayed as fraud probabilities.

Parameters are fixed before holdout evaluation. XGBoost selects maximum validation recall at precision ≥70% with fallback to maximum F1. The other candidates maximize validation F1, ties choosing the highest threshold. The test set never selects parameters, thresholds or promotion. Business error costs/analyst capacity have not been agreed, so F1 tuning is a demonstration policy. No automatic model selection or promotion occurs. Vendor/department fairness, unseen-vendor diagnostics, confidence intervals, concept drift and real-world calibration remain unmeasured.

## Explainability, persistence and serving

Tree SHAP source supports XGBoost raw margins and Isolation Forest native path-length output. The latter is explicitly not an additive explanation of the negated score_samples anomaly score. SHAP execution/additivity is unverified here. [TreeExplainer documentation](https://shap.readthedocs.io/en/latest/generated/shap.TreeExplainer.html) describes supported tree model families. LOF and baseline instead replace each transformed feature with its training median (zero), reporting original-minus-replaced score; deltas are not additive or causal and may create unusual combinations.

Bundles retain preprocessing, model configuration, source/library hashes, split IDs/checksum, dataset/label metadata/checksums, metrics and model files when training is available. Source records/labels stay in private data artifacts; no label input is accepted by inference. Output directories are exclusive-create. Optional local file MLflow tracking never substitutes for retained evidence; requested but unavailable tracking returns a blocked result. No external model/provider calls or extra service.

The API accepts canonical invoice UUIDs, not caller feature vectors, filesystem paths or models. Approved ModelVersion metadata must pin the operator-controlled manifest, feature schema/code and model hashes. Scientific versions are checked before trusted local joblib loading. A hash is integrity evidence, not a sandbox: deploy operator artifacts read-only and never load uploaded pickles. Offline inference helpers are research functions, not an approval bypass for the API.

Migration 0007 adds durable scoring jobs and append-only reviews. Existing model_registry/model_versions/model_evaluations are reused. Jobs recheck current identity/scope, ready snapshot and approved model, lock via PostgreSQL, compute through the same feature/preprocessing/scoring functions and publish audit/results atomically. A rollback leaves a queued job; safe terminal failures are retained. Batch requests allow 1–1000 unique IDs, at most 20 with explanations, one pending job per actor; source snapshots are bounded to two million rows. Global throughput/memory limits still require deployment measurement.

Offline department training and serving reuse the same snapshot scoping, including exclusion of mixed-department payments. Non-admin context requires a single-department trained model; use --department when training. Admin scoring of a single-department model retains that department on its run. Global research bundles cannot obtain independent approval through the current department-only auditor policy. Run the complete review flow with a department bundle; do not bypass scope to deploy the global benchmark. Registration remains a trusted operator command. Approval/retirement now use the JWT-authenticated, versioned governance workflow; legacy direct approval is disabled. Explicit enrollment and independent current evidence are required before inference. Source identity integration exists, while live HTTP/PostgreSQL acceptance remains open.

Flagged transactions start pending_review, then an independent auditor may append dismissed, needs_information or escalated_for_investigation with rationale and previous-review concurrency check. Unflagged is not_flagged, not certified safe. Reviews preserve original scores, and none confirms fraud. Model promotion similarly requires a different auditor and explicit pinned checksum; retirement stops new queued execution. Existing historical results remain evidence of their original version.

## Governance extension — 2026-12-14

This historical research card does not itself approve a model. [AI_GOVERNANCE.md](AI_GOVERNANCE.md) describes per-version ownership, five lifecycle states, independent evidence review, issue mitigation and drift monitoring. Use the [new card template](../../reports/templates/model-card.md) and card API for explicit enrollment. Training dates are owner-attested; previous baseline metrics remain historical, not new drift/performance measurements. No formal NIST/PwC or regulatory certification is claimed.
