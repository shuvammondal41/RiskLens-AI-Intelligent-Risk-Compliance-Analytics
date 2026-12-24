# Risk-control matrix

Implemented registry version 5, with executable Python rules in [engine.py](../../backend/app/modules/risk/controls/engine.py) and versioned policy metadata in [registry.py](../../backend/app/modules/risk/controls/registry.py). This is original illustrative policy for synthetic data, not client policy or an assurance conclusion.

All twenty are automated **detective tests**; several test business processes that would ordinarily contain preventive controls. Every rule accepts dataset, UTC inclusive reporting dates, department scope and an explicit as-of timestamp. Operational facts alone enter detection; ground truth is opened only by the separate evaluator after detection finishes. See [execution, API and limitations](../controls.md).

Potential exposure means unique positive gross invoice/expense obligations at risk, grouped by currency. It is not proven loss, excess settlement or recoverable cash. Payment/PO/vendor exceptions project onto affected invoices; invoice gross is counted once across controls. Unlinked items are explicitly unquantified. Never add per-run exposure summaries; use the aggregate endpoint.

## RC-001 — Duplicate invoice detection

- **Objective:** Pay each obligation once.
- **Business risk:** Duplicate invoice settlement.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** high; pattern. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-001", overrides)`. Posted invoices, same vendor + normalized reference + currency + gross; all as-of context within authorized department.
- **Evidence:** matching invoice IDs, amount, currency; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Verify supplier reference and cancel duplicate.

## RC-002 — Duplicate payment detection

- **Objective:** Settle each instruction once.
- **Business risk:** Duplicate disbursement.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** high; pattern. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-002", overrides)`. Executed payments, same vendor + normalized payment reference + currency + amount. Different references are outside this exact-match rule.
- **Evidence:** matching payment IDs, amount, currency; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Reconcile bank settlement and recover duplicate.

## RC-003 — Missing purchase order detection

- **Objective:** Require documented procurement authority.
- **Business risk:** Unapproved purchasing.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** high; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-003", overrides)`. Posted invoices; missing link is an exception, not an orphan insertion.
- **Evidence:** invoice ID, missing PO reason; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Obtain approved PO or documented exception.

## RC-004 — Invoice and purchase order amount mismatch

- **Objective:** Match invoice net goods to ordered value.
- **Business risk:** Overbilling.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** high; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{"amount_tolerance": "0.01"}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-004", overrides)`. Posted goods invoices with mapped PO lines and same currency; compare net header to PO unit prices × billed line quantities. Partial invoices supported; absent lines/FX are not evaluated.
- **Evidence:** invoice net, ordered value for billed quantity, PO ID; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Reconcile price and quantity with procurement.

## RC-005 — Missing goods receipt

- **Objective:** Pay only received goods.
- **Business risk:** Payment for undelivered goods.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** high; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-005", overrides)`. Goods POs with line data; sum signed receipts/returns through as-of. Missing PO/lines is not evaluated. Service/milestone procurement is outside this goods schema.
- **Evidence:** PO ID, net received presence; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Obtain independent receipt evidence.

## RC-006 — Three-way matching failure

- **Objective:** Match cumulative billed quantity and price to PO and net receipts.
- **Business risk:** Overbilling or short delivery.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** high; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{"amount_tolerance": "0.01", "quantity_tolerance": "0.000001"}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-006", overrides)`. Mapped goods lines; cumulative billed quantities through as-of must not exceed ordered and net received quantities; unit prices within tolerance. Also compare header net with the sum of billed quantities times invoice prices. RC-004 compares to PO prices separately.
- **Evidence:** line IDs, cumulative billed, received and ordered quantities; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Resolve line differences and returns.

## RC-007 — Unauthorized payment approval

- **Objective:** Use active independent approvers.
- **Business risk:** Unauthorized disbursement.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** critical; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-007", overrides)`. Executed payments and their invoice approvals before execution. Latest rejection supersedes prior approval. Missing payment release authority or an inactive signatory at decision time fails. RC-019 owns missing invoice signoff at settlement. Legacy records use employee snapshot activity only when the history table is empty.
- **Evidence:** approval/actor/target IDs, missing authority reason; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Reperform authorization and investigate access.

## RC-008 — Segregation-of-duties violation

- **Objective:** Separate initiation and approval.
- **Business risk:** Self-approved transactions.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** critical; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-008", overrides)`. Executed payments and linked invoices: creator/submitter must differ from approver. Missing actor/approval is not evaluated; unpaid invoices are outside this payment-release test.
- **Evidence:** approval ID, self-approval reason; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Assign independent review and restrict conflicting duties.

## RC-009 — Payment exceeding approval threshold

- **Objective:** Respect recorded delegated monetary authority.
- **Business risk:** Payments beyond mandate.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** high; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-009", overrides)`. Executed payments and linked invoice gross versus recorded approval authority snapshot. Equality passes; missing authority/FX is not evaluated. No current-limit backfill.
- **Evidence:** approval ID, amount, authority; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Obtain sufficient independent authority.

## RC-010 — Split purchase order detection

- **Objective:** Identify potential avoidance of approval limits.
- **Business risk:** Fragmented purchasing bypass.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** medium; pattern. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{"threshold": "10000", "window_days": 1}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-010", overrides)`. Approved POs: same vendor, requester, department, currency in symmetric rolling window; each below threshold, aggregate strictly above. Legitimate recurring orders may alert.
- **Evidence:** peer order IDs, aggregate amount; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Review related orders together.

## RC-011 — Payment to inactive vendors

- **Objective:** Pay only vendors active at execution.
- **Business risk:** Invalid supplier payments.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** high; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-011", overrides)`. Executed payments using latest effective vendor status at payment time. No history or conflicting simultaneous statuses is not evaluated.
- **Evidence:** vendor ID, effective status; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Review vendor history and settlement.

## RC-012 — Shared vendor bank account detection

- **Objective:** Identify linked supplier destinations.
- **Business risk:** Related-party or diverted payments.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** medium; pattern. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-012", overrides)`. Vendors used by in-scope invoices; overlapping active account tokens at as-of across different vendors. Expired/non-overlapping accounts do not match.
- **Evidence:** related vendor IDs; never bank tokens; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Validate beneficial ownership independently.

## RC-013 — Employee and vendor bank account matches

- **Objective:** Identify employee supplier conflicts.
- **Business risk:** Undisclosed interests or diversion.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** medium; pattern. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-013", overrides)`. Active vendor bank tokens at as-of versus employee token observations; absent employee coverage is not evaluated. A match is a conflict indicator, not ownership proof.
- **Evidence:** related employee IDs; never bank tokens; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Investigate conflict and verify ownership.

## RC-014 — Weekend transaction monitoring

- **Objective:** Review non-business-day payments.
- **Business risk:** Unusual payment timing.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** medium; pattern. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{"weekend_days": [5, 6]}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-014", overrides)`. Executed payments; UTC weekday set, configurable calendar days. Public holidays are not modeled.
- **Evidence:** execution timestamp; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Confirm business justification.

## RC-015 — After-hours payment monitoring

- **Objective:** Review payments outside approved UTC hours.
- **Business risk:** Unsupervised disbursement.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** medium; pattern. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{"end_hour": 18, "start_hour": 8}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-015", overrides)`. Executed payments; UTC start inclusive, end exclusive; no locale/DST conversion is asserted.
- **Evidence:** execution timestamp, timezone; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Verify operator and business justification.

## RC-016 — Missing mandatory business data

- **Objective:** Require usable invoice business attributes.
- **Business risk:** Incomplete audit trail.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** high; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{"required_fields": ["invoice_number", "submitted_by_id", "vendor_id", "currency"]}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-016", overrides)`. Posted invoices; configured allowlist of required text/identity attributes. Empty/whitespace fails; database-required malformed rows remain in staging.
- **Evidence:** missing attribute names; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Correct missing source information.

## RC-017 — Unapproved vendor bank account changes

- **Objective:** Use independently approved bank instructions.
- **Business risk:** Payment diversion.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** critical; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-017", overrides)`. Executed payments: bank record must match vendor/destination and effective interval; approval no later than execution, separate changer and approver. Missing bank reference is not evaluated.
- **Evidence:** bank-history ID, reason; never account token; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Independently verify bank change before settlement.

## RC-018 — Excessive employee expense claims

- **Objective:** Review high monthly expense accumulation.
- **Business risk:** Expense abuse.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** medium; pattern. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{"monthly_limit": "5000"}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-018", overrides)`. Submitted/approved/paid expenses; employee + calendar month + currency sum through as-of, including period context. Strictly greater than monthly limit; not proof of abuse.
- **Evidence:** claim IDs, monthly total; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Obtain receipts and manager justification.

## RC-019 — Payment before invoice approval

- **Objective:** Require invoice approval before settlement.
- **Business risk:** Premature unauthorized payment.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** high; policy_violation. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-019", overrides)`. Executed payments with allocations: every linked invoice needs latest effective approved decision by execution. Unallocated payment is not evaluated; equal timestamps pass.
- **Evidence:** invoice IDs, payment timestamp; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Review release process and approval chronology.

## RC-020 — Transactions performed by inactive users

- **Objective:** Review activity during inactive source identity intervals.
- **Business risk:** Stale account misuse.
- **Classification:** Automated application / financial monitoring; detective.
- **Severity / conclusion:** medium; pattern. A policy violation refers only to the stated example policy; no control confirms fraud.
- **Parameters:** shared dataset/date/department/as-of scope; policy overrides `{}`. Parameter changes are recorded in immutable run fingerprints.
- **Implementation / eligibility:** Python `run(snapshot, "RC-020", overrides)`. Invoice submitters, PO requesters, payment creators and expense claimants use the latest source identity event effective at transaction time. Missing coverage is unevaluated. Legacy snapshots without history use linked user activity as limited evidence.
- **Evidence:** identity event and employee ID or legacy user ID with snapshot limitation; target ID, control version, parameters, source checksum retained by run.
- **Exception handling:** missing evidence is `not_evaluated` with reason; a malformed source or execution error fails the run without partial exception publication. Out-of-scope rows are excluded; no-data is a successful zero-coverage run, never a demonstrated pass.
- **Potential financial exposure:** obligation basis described above; masters without linked obligations remain unquantified.
- **Corrective action:** Verify historical access and disable stale sessions.

Maintenance note — 2026-12-13: current registry definition version is 2 following nullable-reference/type-safety repairs. Business thresholds and valid-record detection rules are unchanged. Required corrupt references fail the run explicitly; optional evidence still uses not_evaluated. Existing version-1 evaluation reports remain historical evidence, with no new large-dataset evaluation claimed. See docs/verification-type-safety.md.
