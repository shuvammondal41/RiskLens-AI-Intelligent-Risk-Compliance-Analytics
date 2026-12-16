# Executive KPI dictionary

The dashboard endpoint is `GET /api/v1/reports/executive` with a ready `dataset_id`, inclusive UTC `start` and `end` dates, and an optional administrator-selected `department_id`. Non-administrators always use their assigned department. The maximum interval is 1,096 days. Money is serialized as a currency-to-decimal-string map. Distinct invoice headers are the financial transaction unit. A missing evidence set returns `null` and the interface says **Unavailable**.

| KPI | Calculation and denominator | Time window and limits |
| --- | --- | --- |
| Total financial transactions | Count of posted invoice IDs. No denominator. | Invoice date in selected dates. Excludes payments and expenses to avoid lifecycle double counts. |
| Total transaction value | Sum of gross invoice amounts by ISO currency. No denominator. | Posted invoice date. Currencies are never combined or converted. |
| Flagged transactions | Distinct in-range invoice IDs with a violation from the latest successful run of each control. No denominator. | Successful runs completed in selected dates and exactly matching the selected department scope; all-department view requires global runs. Unavailable with no matching runs. Other control targets are excluded. |
| High-risk transactions | Distinct flagged invoice IDs with high or critical violation severity. No denominator. | Same run and invoice windows. Severity is a screening label, not confirmed fraud. |
| Estimated financial exposure | Gross amount for each distinct flagged invoice, grouped by currency. No denominator. | Same control and invoice windows. A proxy ceiling, not expected loss, and only counted once across controls. |
| Control pass rate | `(eligible − sum(exception_count)) / eligible × 100`. Eligible checks exclude all records listed as unevaluated in the run summaries. | Latest successful run per definition completed in range. Unavailable when no eligible checks. Each control evaluates its own population. |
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

Migration 0013 adds five composite indexes for invoice date and department, control completion, finding creation, remediation due date and evaluation time. Existing indexes support assessment lookup by dataset, risk and assessment timestamp. Applying the migration to populated tables requires a reviewed maintenance window because ordinary index creation may briefly lock writes. See [measured PostgreSQL timings](PERFORMANCE_REPORT.md). Query plans can vary by deployment.

The endpoint caps selected control runs at 1,000, findings at 500 and overdue actions at 100. It returns an explicit error when those limits are exceeded. Viewers receive only their risk summary. Financial, quality, control and finding queries are excluded for that role.
