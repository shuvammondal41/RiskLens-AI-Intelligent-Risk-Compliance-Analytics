# Purchase-to-pay assurance for a synthetic shared-services business

**Independent portfolio case | 2025 financial population | Local verification in December 2026**

## Decision for the audit sponsor

Start with purchase-order exceptions. The independent SQL query and the application identified the same 312 invoices without an order. Assign procurement to reconcile those records against authorized exemptions and retain the evidence for an auditor. Ask HR to verify the single employee–vendor bank match and review the 125 events linked to inactive accounts against the dated identity records.

## Business problem and client scenario

Northstar Demo Services is a fictional enterprise. Its central accounts payable function receives invoices from multiple departments. A reviewer can see an invoice, an approval and a payment for the same obligation. Adding those records together exaggerates exposure. Conversely, treating a missing employee record as a clean control outcome hides an assurance gap.

The synthetic population contained 100,000 posted invoices across 10 departments. Of 500 vendors in the master, 499 appeared on posted invoices. The review covers procurement through payment, employee expenses and the availability of supporting identity records. There was no external engagement or client data.

## Risk assessment

| Risk | Potential consequence | Proposed audit response |
|---|---|---|
| Missing procurement authority | Commitments outside delegated authority | Trace invoice to approved order or documented exemption. |
| Duplicate invoicing and settlement | Repeat cash release | Compare related records and bank settlements before estimating any overpayment. |
| Missing receipts or line mismatches | Payment for unreceived goods | Compare cumulative quantities with receipts, returns and price tolerances. |
| Employee conflict or stale access | Undisclosed related party or misuse of access | Obtain controlled bank tokens and dated identity history. Keep missing coverage visible. |
| Automation bias | An alert or a retrieved paragraph is treated as a finding | Separate screening from investigation and require independent review. |

These priorities are audit planning judgments. A loss estimate would require settlement history, reversals and adjudication.

## Proposed solution and technical implementation

The workbench connects invoice-level search to a versioned control catalogue, evidence, risk assessment, audit findings and remediation. React submits scoped requests to FastAPI. PostgreSQL stores source keys, run parameters, review decisions and audit history. A worker publishes each control result and its evidence in a transaction. A separate research pipeline consumes point-in-time features. An authorized policy search returns source passages for review.

The financial population is defined once at posted invoice header level. The dashboard, CSV source, direct SQL totals and a parsed audit PDF agreed at **USD 3,368,588,825.8500**. For cross-rule exposure, an order or payment traces back to eligible invoices. A separate expense claim counts on its own key. Currency totals stay separate.

## Control testing methodology

1. Generate a deterministic population with seed 20261216 and preserve the checksums. Keep injected scenario labels outside the operational data.
2. Validate the input, commit 1,125,368 operational rows and compare the source population with the database.
3. Execute all 20 controls on the verified CSV snapshot. Inspect exceptions and unevaluated populations separately. Publish all rules against a separate 160-invoice database fixture and compare with source results.
4. Compare every persisted exception set to an independent SQL query at 100,000 invoices. Check the query expectations against a hand-authored ledger and an unrelated dataset.
5. Project supported detections to invoice IDs and compare rule by rule with synthetic scenarios. Pool counts across the 16 rules with positive references. Treat extra detections as provisional until independently reviewed.
6. Challenge overlapping obligations, role boundaries, attachment integrity, decision freshness and closure checks with automated tests.

## Findings and business implications

| Observation | Interpretation and follow-up |
|---|---|
| 624 invoices were flagged by the duplicate rule. | A match identifies a candidate group member. Validate original documents, cancellations and cash movement before calculating loss. |
| 312 invoices lacked an order. | A missing link warrants examination. Check permitted non-PO categories and distinguish process exceptions from integration defects. |
| RC-006 matched 624/624 synthetic positives after adding header reconciliation. Another 312 invoices lacked order evidence. | Investigate missing orders separately from match failures. |
| RC-013 flagged one of 499 represented vendors. RC-020 identified 125 events during inactive identity intervals. | Verify token ownership and employment status before drawing conclusions. |
| The portfolio contained 7,881 unique flagged obligations with USD 71,669,480.2400 gross face value. | This population supports prioritization. Do not book a provision or claim recoveries from it. Dashboard invoice-only exposure uses a narrower definition. |
| XGBoost missed 214 of 480 labelled holdout positives. Only 36 of 52 policy citations met relevance criteria. | Continue deterministic testing and sampling outside the alert queue. Require staff to read cited passages in context. |

## Recommendations and ownership

- **Procurement and accounts payable** should investigate missing-order and duplicate cases, record the original document key and disposition, and obtain independent review of any override.
- **Identity management and HR** should supply effective-dated user mappings and authorized pseudonymous bank comparisons. Reconcile joins to employee and vendor populations before retesting.
- **Internal audit** should sample unflagged records, inspect false negatives and independently verify completed actions using fresh evidence.
- **Model oversight** should define review capacity, obtain adjudicated outcomes, evaluate performance by segment and approve any artifact through independent governance. Restrict policy assistance to evidence retrieval until reviewed answer evaluations exist.

## Verified outcomes and limitations

The control comparison produced 5,713 matched pairs, 169 provisional extra pairs and 121 missed pairs. Micro precision was **97.13%** and recall **97.93%**. These values measure agreement with the generator. They do not establish a fraud detection rate or control effectiveness at a real enterprise.

Offline detection took 37.550 seconds, excluding snapshot preparation. A separate mixed run exercised ten authenticated users through an in-process test client. No comparable manual audit baseline, realized savings, production throughput or assurance opinion exists. [Measurement detail](../../PROJECT_METRICS.md) · [Testing](../../TEST_REPORT.md) · [Release review](../../RELEASE_READINESS.md)
