# AI model governance

RiskLens AI organizes this original portfolio implementation around **Govern, Map, Measure and Manage**, inspired by the voluntary [NIST AI RMF 1.0](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-ai-rmf-10) and its [Core](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/). It does not implement every framework outcome, use an official PwC methodology, or claim formal certification, regulatory compliance auditing or independent assurance. Numeric policies below are illustrative application choices, not NIST requirements.

## Function mapping

| Function | Implemented capability |
| --- | --- |
| Govern | Version inventory, active department owner, administrator-configured approval policy, independent auditor decisions, retained contributors, mandatory human oversight narrative and append-only application history. |
| Map | Required card fields for intended use, business context, stakeholders, potential harms, limitations, training date and mitigation. Artifact/dataset IDs, configuration/output hashes and algorithm remain linked to the existing registry. |
| Measure | Existing reproducible evaluation/SHAP-or-alternative artifacts and evaluation history; canonical-source distribution PSI and missingness; explicit insufficient-data results and local drift demonstration. |
| Manage | Owned AI risks/incidents, mitigation/evidence, independent acceptance/resolution, approval/return/deprecation/retirement, review dates, inference suspension and independent anomaly-alert review. |

Code lives in `backend/app/modules/model_governance/`, with pure workflow rules in `domain.py`, typed API contracts in `api.py`, and SQL/auth/transaction boundaries in `service.py`. `ml/drift.py` is dependency-light monitoring; `ml/governance_demo.py` creates original synthetic shifted features. No new dependency or infrastructure service was added.

## Registry, cards and lifecycle

Existing model_registry/model_versions remain authoritative for name, version, algorithm, artifact checksum, training dataset and optional MLflow reference. The new one-to-one model_governance enrollment adds owner, department, card, policy, lifecycle state, expected revision, review date and approval digest. The card endpoint resolves generator version/configuration/output checksums. Training date is explicitly **owner-attested**; registration time is not presented as a measured training completion time. Evaluations are read from the existing immutable ModelEvaluation history, not copied as invented card scores.

The [model card template](../../reports/templates/model-card.md) covers all four functions. Cards and policies can change only in Experimental or Deprecated. Author/owner history is retained after ownership or role changes, preventing a former author from becoming their own independent approver.

```mermaid
stateDiagram-v2
    [*] --> Experimental: explicit enrollment
    Experimental --> UnderReview: owner submits
    UnderReview --> Experimental: auditor returns
    UnderReview --> Approved: independent evidence review
    Approved --> UnderReview: review / blocking issue / drift
    Approved --> Deprecated: independent auditor deprecates
    Deprecated --> UnderReview: owner resubmits
    Experimental --> Retired: independent retirement
    UnderReview --> Retired: independent retirement
    Approved --> Retired: independent retirement
    Deprecated --> Retired: independent retirement
```

Retired is terminal; create a new artifact/version for further development. The legacy CHECK-backed ModelStatus is preserved: Experimental/Under Review map to registered; Approved to approved; Deprecated/Retired to retired. Historical status is not silently rewritten by migration. Enrolling an old approved version explicitly removes its legacy approval and starts Experimental. **Unenrolled versions cannot score**, even if their legacy status says approved. Inventory labels them `not_enrolled` rather than inventing a reviewed state. Drain or explicitly resubmit queued legacy work; no automatic migration/promotion occurs.

The existing trusted operator registration command still creates registry/version/evaluation entries from checksum-verified local bundles. Its direct approve/retire options now fail with instructions to use the governance API, so they cannot bypass the new workflow. No HTTP model-binary upload or unsafe caller-selected artifact path is introduced.

## Approval and oversight

Each mutation locks model_versions then model_governance and checks the client's revision. Governance changes, history and audit insertion share the API transaction; failed commit rolls everything back. Enrollment uniqueness and `(governance_id, revision)` uniqueness prevent duplicate histories. All writes require a rationale or evidence. Read pagination is bounded and ordered; it reports `has_more` rather than inventing a total.

Only an independent Internal Auditor may approve, return, deprecate or retire. Administrators cannot approve. Current/historical card authors, owners, submitters and monitoring contributors cannot approve their own model after changing roles. Evaluation authors cannot approve their own evaluation. Only an owner or administrator submits/edits; only administrators change approval thresholds. Owners must be active and in the single model department.

Default policy version 1 requires precision ≥0.10, recall ≥0.10, FPR ≤0.50, at least 30 evaluation records, evidence no older than 90 days, PSI <0.25 and at least 100 valid observations per monitored feature/window. Review interval is 90 days. These permissive synthetic-demo values are **not production risk appetite recommendations**; passing thresholds never auto-approves a model. Model-specific thresholds require an administrator edit and independent review.

Approval also requires version-matched evaluation/drift IDs, training-dataset lineage, recorded explanation evidence, canonical department monitoring, no unresolved high/critical issues, complete card and active owner. Snapshots retain evidence IDs and checksums; approval digest binds version, dataset, card, policy, owner, department, feature schema and artifact checksum. Future-dated/stale or missing metric evidence is rejected. On the review due date inference is denied, even without a scheduler. An auditor can move the version back to review; no automatic renewal exists.

High/critical issues and detected/insufficient drift evidence suspend an Approved model into Under Review. Independent review is required again after remediation. Suspensions do not declare fraud, performance degradation or a regulatory breach. Lower-severity issues remain visible with owners, deadlines, mitigation plans and overdue indicators. Risk acceptance requires independent rationale; incidents must be resolved rather than accepted. Historical issue owners/openers and model contributors cannot close their own issues.

Existing anomaly scoring marks every flagged transaction `pending_review`; this includes all high-risk alerts. Use `POST /api/v1/anomalies/runs/{run_id}/invoices/{invoice_id}/reviews` and its GET history route. Only an independent auditor can record dismissed, needs_information or escalated_for_investigation, with rationale and optimistic previous-review ID. An alert is never confirmed fraud automatically. Deprecated/retired models cannot create new scores; old alerts remain reviewable. In-flight scoring holds the model/governance locks through commit; suspensions serialize behind it, rather than claiming instantaneous cancellation.

## Monitoring methodology

The API derives three **monitoring features** from immutable canonical posted USD invoices: log absolute amount, Decimal-calculated relative PO amount difference, and invoice weekday. It does not claim to monitor all 17 training features. Orders must match department/currency and precede the invoice. Missing/ineligible PO context becomes an explicit missing observation. Other currencies/statuses are outside this explicit cohort, never implicitly converted. Choose and review baseline dates within the appropriate training population; the API identifies the training dataset but does not reconstruct an exact fitted-row reference set automatically.

Reference and observed windows are date-ordered, completed and bounded; each is at most 367 days and 5,000 rows. The API rejects larger cohorts rather than silently sampling/truncating. Reference rows come from the version's training dataset; observed data must be ready. Scope is the governed department. Features and source windows are hashed and stored in DriftReport with counts, bin configuration and methodology version. No caller-supplied feature vector or reported PSI is trusted as canonical monitoring evidence.

PSI = Σ (observed_share − reference_share) × ln(observed_share/reference_share). Quantile cuts are fitted on reference only (ten requested bins, duplicate cuts collapsed), with an additional missing-value bin. Constant references use explicit below/equal/above bins. Each bin receives 0.5-count Jeffreys smoothing before normalization. Tails are included, no rows are discarded, and bin counts sum to input rows. Fewer than the required valid numeric values yields `insufficient_data` and null PSI, not zero drift. Finite inputs, aligned schemas and bounds are enforced. The threshold is configurable and inclusive at the boundary: PSI ≥ threshold raises drift.

PSI is sensitive to binning, smoothing, sample size, selection, seasonality and reference choice; it is not a calibrated p-value or proof of causality. The demo's large shifts are deliberate test scenarios, not a claim of general detection power. Data quality monitoring here quantifies missingness/valid sample availability; the separate ingestion quality module and card narrative supply broader quality context. A card statement alone does not verify data accuracy or fairness.

**Feature drift and actual performance degradation are different.** Current held-out evaluation metrics/history are available, but delayed post-deployment outcomes have not been collected or evaluated in this phase. Drift reports explicitly return `performance_degradation: not_measured`. Comparable independently validated labels, populations, frozen thresholds and uncertainty analysis are required before asserting a decline in precision/recall or attributing it to drift. No performance loss, bias/fairness assurance or fraud accuracy is inferred from PSI.

## APIs and roles

All routes below are under `/api/v1/model-governance`, use current server-side authentication and department/model scope, and reject viewer access to model source. No identity/role can be supplied in request bodies. POST/PUT bodies are bounded to 16 KiB/ten seconds before parsing; narratives are bounded text and unknown schema fields are rejected.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /models | Inventory, including explicitly unenrolled legacy versions |
| GET | /models/{model_id}/versions | Scoped versions/artifact lineage |
| POST | /versions/{version_id}/enrollment | Explicit card/owner/policy enrollment |
| GET / PUT | /versions/{version_id}/card | Resolve complete card / revise eligible context |
| POST | /versions/{version_id}/actions | Submit, return, approve, resubmit, review, deprecate, retire |
| GET | /versions/{version_id}/evaluations | Recorded evaluation history |
| GET / POST | /versions/{version_id}/drift | Distribution reports / canonical window comparison |
| GET | /versions/{version_id}/approvals | Full immutable decision/change history |
| GET / POST | /versions/{version_id}/risks | AI risks and incidents / create owned issue |
| POST | /versions/{version_id}/risks/{issue_id}/actions | Mitigate, independently resolve/accept |

Administrators/analysts enroll and monitor; owner/administrator edits cards, administrators alone alter policies. Auditors read and independently review; all three roles may report issues. Model lifecycle actions have additional domain checks beyond route admission. Executive Viewers remain on authorized aggregate risk reports, not raw model governance records. API schema/Swagger is authoritative for typed bodies. Reload the card revision after every monitoring/issue write; stale retries receive 409. There is no general-purpose approval bypass, arbitrary execution/tooling or extra ML service.

## MLflow and development commands

Reuse the training pipeline's optional operator-selected **local file MLflow tracking** for parameters, evaluation metrics and manifest artifacts (`python -m ml.pipeline ... --mlflow-uri file:/absolute/private/path`). Its run ID is retained in the registry/card API. SQL governance decisions remain authoritative; MLflow registration does not approve a model. No MLflow server/container, automatic promotion or new tracking dependency was added. MLflow itself was not executed in this phase.

```bash
# Complete environment required for API/database work:
.venv/bin/python -m pip install '.[dev,data,ml,tracking]'
.venv/bin/python -m alembic upgrade head
# Pure tests and offline demonstration work in the existing partial environment:
.venv/bin/python -m pytest tests/model_governance -q
.venv/bin/python -m ml.governance_demo --seed 42 --rows 2000 --output-dir reports/generated/my-governance-drift
# Real runtime gates (only against the disposable configured PostgreSQL):
RUN_MIGRATION_TESTS=1 .venv/bin/python -m pytest tests/backend/integration/test_model_governance.py tests/backend/integration/test_migrations.py -q
```

Choose a new output directory: exports never overwrite previous evidence. Demo CSVs contain reference, independently drawn stable, and shifted **synthetic feature observations**, not financial transaction ledger rows. No model/provider is invoked. Migration 0012 is additive; empty downgrade to 0011 is supported, but populated enrollment refuses destructive rollback. See [schema details](../engineering/DATABASE_SCHEMA.md) and [verification](../verification-ai-governance.md).

## Actual demonstration and limits

Retained `reports/generated/ai-governance-drift-v1-final/`: seed 42, 2,000 rows in each of three CSV cohorts (6,000 feature rows). Stable PSI: approval duration **0.0144332715**, log amount **0.0320715353**. Shifted PSI: approval duration **3.6338990769**, log amount **3.4198546369**. At threshold 0.25 both shifted features flagged, neither stable feature flagged; shifted duration missingness is 10%. Generation, comparison and CSV hashing took **0.026652958 s** on the recorded environment. No model performance or end-to-end API latency was measured.

Available selected suite: **753 passed / five skipped (2.26 s)**, including 64 new pure governance tests and existing dynamic route-policy regressions. Backend HTTP/SQL/mapper/grants/concurrency tests are authored but cannot run here because FastAPI/SQLAlchemy/PostgreSQL are unavailable; mypy is missing. The initial test collection collision was corrected by making the new test directory a package. Local source checks are not deployment acceptance. Complete dependency installation, clean migration/parity/rollback/retention checks, signed-session authorization, concurrency/audit-failure tests, full ML explanations, secret/dependency scans and operating procedures remain release gates. No frontend governance UI, automated scheduler/notifications, general compute quotas, fairness evaluation or regulatory certification is claimed.

The measured CLI environment was Python 3.12.13 / cached NumPy 2.5.4, differing from the declared NumPy 2.2.6 pin. Seed/source/data/environment hashes make this local run reviewable; they do not prove clean pinned-stack reproduction. No package pin was changed for this demonstration.
