# Executive KPI dictionary

The dashboard endpoint is `GET /api/v1/reports/executive` with a ready `dataset_id`, inclusive UTC `start` and `end` dates, and an optional administrator-selected `department_id`. Non-administrators always use their assigned department. The maximum interval is 1,096 days. Money is serialized as a currency-to-decimal-string map. Distinct invoice headers are the financial transaction unit. A missing evidence set returns `null` and the interface says **Unavailable**.

| KPI | Calculation and denominator | Time window and limits |
| --- | --- | --- |
| Total financial transactions | Count of posted invoice IDs. No denominator. | Invoice date in selected dates. Excludes payments and expenses to avoid lifecycle double counts. |
| Total transaction value | Sum of gross invoice amounts by ISO currency. No denominator. | Posted invoice date. Currencies are never combined or converted. |
| Flagged transactions | Distinct in-range invoice IDs with a violation from the latest successful run of each control. No denominator. | Successful runs completed in selected dates and exactly matching the selected department scope; all-department view requires global runs. Unavailable with no matching runs. Other control targets are excluded. |
| High-risk transactions | Distinct flagged invoice IDs with high or critical violation severity. No denominator. | Same run and invoice windows. Severity is a screening label, not confirmed fraud. |
| Estimated financial exposure | Gross amount for each distinct flagged invoice, grouped by currency. No denominator. | Same control and invoice windows. A proxy ceiling, not expected loss, and only counted once across controls. |
| Control pass rate | `(eligible − sum(exception_count)) / eligible × 100`. Eligible checks exclude all records listed as unevaluated in the run summaries. | Latest successful run per rule code across definition versions completed in range. Unavailable when no eligible checks. Each control evaluates its own population. |
| Control failure rate | `sum(exception_count) / eligible × 100`. Inconsistent counts return HTTP 409. | Same runs. Exceptions may be multiple per transaction across controls. |
| Open audit findings | Findings created during range with current status other than closed. No denominator. | Engagement visibility and selected department. Current status can change after the end date. |
| Overdue remediation actions | Open action IDs whose due date precedes the selected end date, linked to visible open findings. No denominator. | Current action status. Limited to visible findings created in the interval. |
| Average residual risk score | Arithmetic mean of current non-stale assessment residual scores. Denominator is currently assessed open risks. | Assessment timestamp before end date. An illustrative ordinal score, not monetary exposure. |
| Critical risks | Current assessed open risks with inherent likelihood × impact at least 20. No denominator. | Assessments before end date. Simplified illustrative severity band. |
| Data quality score | Latest validation report score for the visible dataset and department. No denominator in this summary. | Validation created in range. See DATA_QUALITY.md for its weighted rule methodology. Viewer access is unavailable. |
| Model precision | Latest evaluation `model.test.precision`, true positives / predicted positives. | Evaluation created in range on the selected dataset. Department summaries are unavailable because evaluations lack department attribution. Synthetic labels are not real fraud ground truth. |
| Model recall | Latest evaluation `model.test.recall`, true positives / reference positives. | Same evaluation and limits as precision. |
| Compliance assessment coverage | Current non-stale scored open risks / all open risks × 100. | Risk creation and assessments before end date. A risk review proxy, not a regulatory compliance determination. |

The endpoint also returns monthly transaction and exposure rows, current risk severity and category counts, departmental comparisons, control check counts, the 5×5 inherent risk matrix, visible recent findings, visible overdue tasks and the selected model metrics. When a user lacks raw-record permission, underlying cards do not act as links. A report may contain fewer elements because of department and engagement restrictions.

## Indexes and performance

Migration 0013 adds five composite indexes for invoice date and department, control completion, finding creation, remediation due date and evaluation time. Existing indexes support assessment lookup by dataset, risk and assessment timestamp. Applying the migration to populated tables requires a reviewed maintenance window because ordinary index creation may briefly lock writes. See [measured PostgreSQL timings](docs/release/PERFORMANCE_REPORT.md). Query plans can vary by deployment.

The endpoint caps selected control runs at 1,000, findings at 500 and overdue actions at 100. It returns an explicit error when those limits are exceeded. Viewers receive only their risk summary. Financial, quality, control and finding queries are excluded for that role.

## Current dashboard risk indicators

These indicators use the latest successful execution of each rule code completed in the selected dates, in the exact dataset and department scope. The invoice period is the run's own tested period. It may differ from its completion period. Each rule can emit at most one exception per evaluated invoice. Divide the exception count by records processed less unevaluated records, multiply by 100 and round to two decimal places. Missing runs and zero denominators are unavailable. The risk-only viewer receives no indicator details.

| Indicator | Rule | Numerator |
|---|---|---|
| K01 duplicate invoice rate | RC-001 | Invoices with a duplicate candidate |
| Missing order rate | RC-003 | Invoices without a linked order |
| K05 three-way mismatch rate | RC-006 | Evaluated invoices with a line match failure |

RC-003 has no procurement-exemption field and therefore cannot measure unauthorized purchases. The proposed K04 definition remains distinct. Do not combine these rates or treat an unavailable denominator as 100% compliance.

## Procurement indicators, policy KRI-1

Open **View indicators** on Executive Dashboard. The optional request `GET /api/v1/reports/indicators` uses dataset_id, start, end, currency and an optional department_id. It requires an administrator, analyst or auditor. The server enforces the actor's department. No viewer access. This source-based catalogue is independent of the three latest-run diagnostics above. Codes refer to the planned K definitions, not the similarly numbered RC implementation.

Dates are inclusive UTC dates. The cutoff is the next midnight, exclusive. Use one currency per request. Rates are percentages rounded to two decimal places. Numerators and denominators remain available as strings. Population, evaluated and excluded counts explain coverage. An empty denominator is unavailable. Where an indicator requires an amount, incomplete evaluation suppresses that amount. The 100,000-invoice run uses USD. Fixed thresholds are illustrative policy choices and require owner review before use with other currencies.

| Code | Calculation and grain | Boundary and evidence |
|---|---|---|
| K01 | Duplicate members / posted invoices with usable numbers | Same vendor, case-folded trimmed reference, currency and gross. Count both members, excluding blanks. |
| K02 | Active vendors with a shared token / active vendors with known bank evidence | Vendors represented on scoped invoices. Latest dated status, valid destination at cutoff. Count each vendor once even with multiple accounts. No raw token leaves SQL. |
| K03 | Invoices with incomplete onboarding / posted invoices | Missing tax ID, missing or late onboarding or no recorded vendor approval by the invoice date. Tax identity is a snapshot field. |
| K04 | Invoices without complete authorized PO links / posted invoices | Each goods line needs an approved or closed order from that vendor, linked to its PO line, with order and recorded approval by the invoice date. No line evidence also fails. The source has no exemption field. This policy requires orders for every posted invoice. |
| K05 | Invoices with quantity or value mismatch / fully linked and authorized invoices | Cumulative billed lines through cutoff including pre-period history. Compare to the lesser of ordered and net received quantity. Subtract returns. Quantity tolerance 0.000001 and goods amount tolerance 0.01, including header net versus line totals. |
| K06 | Invoices exceeding unit-price tolerance / linked authorized invoices with positive PO prices | Any absolute deviation strictly above 1% of PO unit price. Zero price is ineligible. |
| K07 | Premature payments / evaluable executed payments | Check the latest decision at release for every allocated invoice. Missing or rejected approval fails. Exact timestamp ties are excluded when precedence cannot be established. |
| K08 | Invoices signed by the submitter / signed invoices with identifiable participants | Latest invoice decision before cutoff. Compare employee IDs. |
| K09 | Invoices with authority breach / posted invoices | Fail absent approval, missing actor, missing or wrong-currency authority or limit below gross. Equality passes. Use the limit recorded with the decision. |
| K10 | Orders in suspect groups / approved or closed orders with identified requester and amount strictly between 0 and 10,000 | Fixed UTC day, vendor and requester within the reporting scope. At least two members and sum strictly over 10,000. Count orders once. Day boundaries may miss splits. |
| K11 | Settled invoices paid late / fully settled invoices | First instant cumulative executed allocations reach gross. Late begins the day after contractual due date. Unsettled records are excluded. |
| K12 | Sum of positive unpaid balances on overdue invoices | Gross less executed allocations by invoice. Strictly past due at reporting end. No grace period. |
| K13 | Sum of excess allocations over gross | Count the excess only when greater than 0.01. The same obligation cannot contribute to both K12 and K13. |
| K14 | Payments to blocked or inactive vendors / payments with dated vendor state | State effective at execution. Later reactivation cannot cure an exception. |
| K15 | Allocated spend for the top five vendors / all allocated spend | Aggregate once per vendor before ranking. Population reports vendor count even below five. Zero spend is unavailable. Incomplete allocation, vendor or currency inconsistency or negative amounts withhold the result. |

K07, K14 and K15 use executed payments in the period with allocations fully within scope. K11–K13 measure the selected invoice cohort using allocations through cutoff. Pending, failed and reversed statuses are excluded. Missing allocations on an invoice mean no recorded settlement. Negative or inconsistent allocations are excluded from settlement analysis and prevent amount totals. Source events are effective-time observations, without a bitemporal correction log.

Never add the two balance indicators to gross flagged value, risk estimates or finding exposures. The control evaluator keys an obligation by type, ID and currency. The executive gross total uses membership in a set of flagged invoice IDs, avoiding multiplication by violation count. The audit report totals posted headers separately from individual finding estimates.

[SQL implementation](backend/app/modules/reporting/indicators.py) · [Hand-calculated PostgreSQL test](tests/backend/integration/test_indicators.py) · [Observed results](PROJECT_METRICS.md)
