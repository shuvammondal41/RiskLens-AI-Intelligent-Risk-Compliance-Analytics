# Power BI analytical model

Revision 0014 creates five PostgreSQL views. They are analytical source projections, not authorization boundaries. Do not grant them to browser, broad runtime, or unscoped third-party accounts. Use a restricted reporting credential with appropriate database policy or the authorized API export datasets. Preserve dataset and department filters in every query and apply Power BI row-level security for each audience. The application export endpoint is the supported scoped data release path.

## Star schema and grain

| Fact table (SQL view) | Grain/key | Measures | Dimensions |
| --- | --- | --- | --- |
| `bi_transaction_analysis` | One invoice header / `dataset_id,invoice_id` | `gross_amount`, exception flag | Dataset, Department, Vendor, Invoice Date, Currency |
| `bi_control_effectiveness` | One execution / `dataset_id,run_id` | Records processed, exception count | Dataset, Department, Control Definition/Version, As-of Date |
| `bi_risk_assessment` | One risk with latest assessment / `dataset_id,risk_id` | Inherent/residual score, recorded exposure | Dataset, Department, Category, Assessment Date, Currency |
| `bi_audit_findings` | One finding / `dataset_id,finding_id` | Recorded estimated exposure | Dataset, Department, Engagement, Severity, Due Date, Currency |
| `bi_remediation_tracking` | One action / `dataset_id,action_id` | Overdue flag | Dataset, Department, Finding, Owner, Due Date |

Build `DimDataset`, `DimDepartment`, `DimDate`, `DimCurrency`, `DimControl`, `DimEngagement`, and `DimOwner` as distinct, unique-key dimension tables from a restricted source. Include `dataset_id` in composite relationship keys to avoid cross-snapshot joins. Where Power BI cannot model composite keys directly, create stable surrogate keys by concatenating dataset UUID and source UUID with a delimiter in Power Query. Date roles (invoice date, assessment date, due date) should use separate role-playing date dimensions or explicit inactive relationships with `USERELATIONSHIP`. Use single-direction dimension-to-fact filtering. Avoid direct fact-to-fact relationships: a finding, invoice and control violation may be many-to-many. Do not add exposure or invoice amounts from different facts into one total.

## Suggested DAX measures

```dax
Posted invoice count = CALCULATE(COUNTROWS(FactTransaction), FactTransaction[status] = "posted")
Posted amount = CALCULATE(SUM(FactTransaction[gross_amount]), FactTransaction[status] = "posted")
Flagged invoice count = CALCULATE(COUNTROWS(FactTransaction), FactTransaction[has_control_exception] = TRUE())
Control exception rate = DIVIDE(SUM(FactControl[exception_count]), SUM(FactControl[records_processed]))
Open findings = CALCULATE(COUNTROWS(FactFinding), FactFinding[status] <> "closed")
Overdue actions = CALCULATE(COUNTROWS(FactRemediation), FactRemediation[is_overdue] = TRUE())
```

Place `DimCurrency[currency]` in the filter context of every monetary card and display the selected currency. A blank or multi-currency selection should suppress the amount card; do not silently aggregate currencies. `DIVIDE` returns blank on a zero denominator by default ([Microsoft DAX guidance](https://learn.microsoft.com/en-us/power-bi/guidance/dax-divide-function-operator)). `Control exception rate` is a run-level result ratio, not proven control effectiveness. Use a single accepted run per control/scope/window when an executive measure must avoid rerun duplication.

## Dashboard layout

1. **Executive overview:** dataset/period/department/currency selectors; posted count and amount, open findings, overdue actions, and source coverage notes.
2. **Transaction analysis:** monthly volume/amount, vendor distribution, exception-filtered invoice drillthrough. Keep invoice header grain.
3. **Controls:** run status and processed/exception counts by control version; separate failed runs and ineligible records.
4. **Risks:** category and department heatmap of latest nonstale scores; show unassessed/stale separately.
5. **Audit and remediation:** finding severity/status, recorded exposure by currency, action due dates and verification status.

Every page should show dataset version, date window, last refresh, filter scope, and a link or ID to underlying source records. Findings and exception indicators are human-review signals, not confirmed fraud or loss.

## Refresh and reconciliation

For direct PostgreSQL import, use least-privilege reporting credentials and filter by dataset, authorized department and period before loading. Refresh after a ready dataset snapshot is published and relevant workflow writes commit. Compare `COUNT(DISTINCT invoice_id)` and `SUM(gross_amount)` by `dataset_id,status,currency` against `invoices` with the same filters; compare fact counts with the source tables. For API exports, fetch successive 10,000-row pages and reject duplicate source IDs across pages. Refresh the whole selected snapshot if source rows changed during extraction.

For eligible date-partitioned facts, Power BI incremental refresh uses case-sensitive `RangeStart`/`RangeEnd` parameters, a half-open date filter, and a policy configured in Desktop; verify query folding and the published refresh ([Microsoft instructions](https://learn.microsoft.com/en-us/power-bi/connect-data/incremental-refresh-configure)). Workflow facts can update older rows; refresh their affected windows or reload fully. The migration only supplies SQL views and design documentation. No `.pbix` file has been generated or verified.

## Reader role in revision 0015

The NOLOGIN risklens_reader group has SELECT on the five analytical views. It has no default access to new tables. The views span all departments, so grant membership only to a trusted organization-wide reporting principal. Use scoped API exports for restricted audiences. Recheck inherited roles, existing direct grants and refresh accounts before moving to 0015. A downgrade removes reader access to the views and keeps the base-table revocations.
