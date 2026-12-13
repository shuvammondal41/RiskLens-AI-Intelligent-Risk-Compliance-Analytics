# Illustrative enterprise risk methodology

Version 1.0.0, 2026-12-13. This portfolio implements an **illustrative** risk register, assessment and review workflow. It is not an official PwC risk scoring methodology, is not affiliated with PwC, and does not establish ISO/COSO conformity, certification, audit assurance or regulatory compliance.

The design draws on identifying, analysing, evaluating, treating, monitoring and communicating risks described in [ISO 31000's public overview](https://www.iso.org/standard/31000), and on connecting risk management with strategy and performance in [COSO's public ERM overview](https://www.coso.org/enterprise-risk-management). These are principles informing this original demonstration, not a reproduction of either framework's proprietary guidance or an assertion that either prescribes the equations below.

## Register and assessment contract

A risk has a UUID and human code unique within a ready source dataset. Its profile records title, description, category, business process, department, active same-department owner, root cause, mitigation strategy, review date, pinned policy version and optional risk-specific appetite limit. Department and source dataset cannot be edited: reassignment across scope requires a separately identified risk with explicit provenance. A new profile must be complete; mitigation may be empty until treatment is proposed.

Each immutable assessment records human assessor/time/rationale, likelihood, financial impact level, operational impact level, combined impact, estimated combined control effectiveness, inherent/residual scores, severities, appetite and whether residual risk is within it. Financial exposure is an optional **estimate** in NUMERIC(20,4), paired with a three-letter currency and serialized as a decimal string. It is not expected loss or an automatically calculated control benefit. A financial level is a documented ordinal judgment, not derived from currency thresholds; do not imply monetary calibration that has not been agreed.

Assessment details freeze the full policy configuration, register context, associated control-definition versions and supporting evidence IDs. Control effectiveness is one human estimate of the combined relevant controls. The application never sums or multiplies individual effectiveness estimates, derives effectiveness from the number of controls, or infers it from anomaly-model accuracy. Any nonzero effectiveness requires at least one mapped control. Every assessment requires at least one preserved evidence link; a note is an explicitly human statement, not independently verified proof.

## Scale and formulas

Likelihood and both impact dimensions accept **strict integers 1–5**. Policy versions configure five likelihood descriptions and five impact descriptions. The defaults below are qualitative examples, without probabilities, time horizons or monetary thresholds. Assessors must specify applicable context and reasoning in their rationale.

| Level | Illustrative likelihood | Illustrative impact |
| ---: | --- | --- |
| 1 | Rare | Minor |
| 2 | Unlikely | Limited |
| 3 | Possible | Material |
| 4 | Likely | Major |
| 5 | Almost certain | Severe |

```
impact = max(financial impact level, operational impact level)
inherent risk = likelihood × impact
residual risk = inherent risk × (1 − estimated control effectiveness)
```

Effectiveness is a decimal from 0 through 1, up to four decimal places: submit `"0.80"` for 80%, not `"80"`. Decimal arithmetic is used throughout. For likelihood 5, financial impact 5, operational impact 2 and effectiveness .8: impact=5, inherent=25, residual=5.0000. At zero effectiveness residual equals inherent; at 1.0000 it is mathematically zero. Financial estimates are preserved and are **never discounted** using this score formula.

Policies provide three strictly ascending positive severity boundaries no greater than 25. Default ranges cover residual scores continuously, including zero:

| Severity | Default score range |
| --- | --- |
| Low | 0 ≤ score < 5 |
| Medium | 5 ≤ score < 10 |
| High | 10 ≤ score < 15 |
| Critical | 15 ≤ score ≤ 25 |

Appetite is a configurable score limit from 0 to 25. Precedence: explicit risk limit, otherwise the category limit, otherwise the policy default (illustratively 6). A risk is within appetite when residual ≤ limit, including equality. Policy categories and category limits are configurable; the illustrative defaults are financial, operational, compliance, fraud risk, cyber/data and third party. A policy is immutable; an admin creates another version rather than changing previous results. Choosing a new version for a risk requires an explicit profile edit and reassessment. No policy is silently seeded or presented as management approval.

## Workflow and independent review

| Action | Permission and guard | Result |
| --- | --- | --- |
| Create | Admin or analyst; analyst assigns self, active owner in department, ready source | Open risk, version 1, unassessed/stale |
| Edit | Current analyst owner or admin, expected version, risk not closed | Complete profile replacement, open, assessment stale |
| Map control / link evidence | Owner/admin, expected version, correctly scoped existing target | Append preserved link, open, assessment stale |
| Assess | Owner/admin, complete current profile, supporting evidence, controls for nonzero effectiveness | Append immutable assessment, open, assessment current |
| Review | Auditor different from current owner, creator and assessor; current assessment/evidence; review date not overdue | Append review of that exact assessment; status unchanged |
| Accept | Same independence and freshness guards; assessment previously reviewed and residual within appetite | Accepted; escalation flag cleared |
| Escalate | Owner/admin; rationale; not closed | Open with escalated=true; preserved scores remain visible |
| Mitigate | Owner/admin; nonblank mitigation strategy; not closed | Mitigating; existing escalation remains until acceptance/closure |
| Close | Independent auditor; accepted or mitigating; current reviewed assessment, evidence, within appetite, nonoverdue review date | Closed; escalation cleared; prior scores retained |
| Reopen | Owner/admin; closed risk; rationale | Open, assessment stale; new assessment/review required |

A past review does not authorize acceptance of a newer assessment. Context/control/evidence edits invalidate freshness rather than rewriting history. A review can record a risk above appetite, but acceptance and closure cannot override it: escalate and mitigate/reassess instead. An auditor may explicitly resolve an escalation by accepting/closing a now-reviewed within-appetite risk. The four stored lifecycle statuses remain open/mitigating/accepted/closed; escalation is an orthogonal flag with an immutable rationale event, not a silently substituted score.

Every mutation uses the expected lock_version and a row lock; stale versions conflict. The profile change, versioned before/after event and audit log commit atomically. Readable change history records actor, rationale, timestamp and exact assessment ID. Closed risks are preserved, not deleted. The application does not autonomously accept, mitigate or close risks from ML/control outputs. Human closure means the stated treatment/review criteria were met; it does not certify that future risk is zero.

## Supporting evidence and signals

- Note: original bounded human description, hashed/preserved; no external URLs are fetched and no file upload is added.
- Control exception: dataset-qualified violation and its department-scoped execution evidence; organization-wide runs cannot be linked to a department risk through an admin bypass.
- Anomaly alert: same dataset and department, succeeded scoring run, flagged member invoice, pinned model-version/score snapshot and canonical invoice scope. It remains an **unconfirmed recommendation**.
- Existing audit evidence: same dataset, collector in the risk department and an invoice in that department. Document-chunk/control/payment references are rejected where their separate ACL/allocation context is unavailable; use a direct scoped control or invoice evidence instead.

Source controls, anomaly results, invoices and audit evidence are not changed by a link. Append-only snapshots/checksums preserve what the reviewer saw even if the original mutable scoring job is later altered. A checksum is integrity/provenance evidence, not a claim that source records or runtime credentials are tamper-proof. Repeated evidence links are retained as explicit human actions; mappings to the same control version are idempotent. No exposure amounts are summed across linked signals or risk entries: those can concern the same underlying obligation.

## Heatmap and trends

The heatmap always contains all 25 **inherent** likelihood/max-impact cells, populated from the latest current assessment for each nonclosed risk as of the supplied UTC timestamp. It reports unscored/stale risks separately. It does not invent residual likelihood/impact coordinates from a scalar residual score. A populated cell means observations in the register, not actual incident frequency or loss probability. Category and policy definitions can differ; ordinal positions alone do not establish comparable economic severity.

Monthly trends reconstruct each risk's latest event/assessment at month end (or the specified end timestamp), count each nonclosed risk once and exclude stale/unscored records from the mean. No-data means null, not a fictional zero score. A mixed-policy cohort suppresses its mean and reports mixed_policy_configurations=true; counts remain reported. Closed risks leave active counts after their closure event. When legacy context is explicitly adopted, created_by identifies the adopter of the new context, not an unknown historical originator. History before that adoption event is not invented: legacy_without_history is reported separately.

Analytics are bounded to 5,000 scoped risks and 100,000 event/assessment rows each, maximum 36 calendar months; exceeding bounds returns an error, never a silently truncated heatmap. Reads use explicit as-of filters and deterministic ordering; multi-query HTTP reads have not been tested for a consistent snapshot under concurrent commits. Reconcile a frozen export/transaction before using them as formal audit evidence. There is no currency aggregation, portfolio expected-loss model, residual-risk probability or implemented KRI implied by these APIs.

## Limitations of the illustrative model

Ordinal labels are not ratio-scale measurements: multiplying them produces a prioritization index, not a mathematically validated probability × loss. Equal products can hide materially different likelihood/impact combinations. Taking max of two impact dimensions is a disclosed conservative choice, not a universal rule. Linear effectiveness reduction assumes away control dependencies, uncertainty, correlated failure, changing threats and time-varying effectiveness. Effectiveness is a judgment requiring evidence; even a computed residual zero is not proof of elimination. Appetite and thresholds are examples until approved for a specific organization. Historical averages can obscure outliers; no automatic model result or control count proves effectiveness. Real financial calibration, legal applicability, opportunity risks, stress testing, aggregation/correlation and governance design require additional expert work.

## Runtime status

Source APIs, model extensions, migration 0008 and tests are implemented; actual PostgreSQL/migration/HTTP authorization acceptance remains blocked by unavailable backend packages/tools. Trusted authentication integration is absent, so business endpoints deny by default. See [risk APIs and commands](docs/enterprise-risk.md), [actual verification](docs/verification-enterprise-risk.md) and [metrics ledger](PROJECT_METRICS.md). No claim of an official PwC methodology or certified ISO/COSO implementation is made.
