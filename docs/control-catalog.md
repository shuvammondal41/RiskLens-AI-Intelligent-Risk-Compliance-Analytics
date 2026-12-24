# Planned automated controls and KRIs

This file preserves the original proposed C and K definitions. The implemented [RC catalogue](audit/RISK_CONTROL_MATRIX.md) and [indicator definitions](../KPI_DICTIONARY.md) take precedence. The dashboard exposes all 15 period indicators and retains three latest-run diagnostics. Proposed identifiers are not a one-to-one mapping to implemented rules.

## Evaluation contract

Run scope is an immutable ready dataset, explicit reporting window, as-of timestamp, policy version and currency. Event-time controls use effective state at the triggering event. All tolerances/windows/limits come from validated run policy, persisted with results. A failing result records source IDs, observed/expected values, applied parameters and methodology; missing required source evidence returns `not_evaluated` and a reason. An execution exception returns `error` and prevents a complete-run badge. Emit one per eligible entity unless the definition specifies a stable group. Record eligibility and evaluated coverage; do not treat ineligible rows as passes.

All controls require normal/pass, exception/fail and exact-boundary tests, plus relevant missing-data tests. Date boundaries are inclusive only where explicitly stated. Monetary comparisons apply documented currency rounding. Below, `>` means the threshold itself passes; `within W days` includes both endpoints.

| ID | Control and risk | Evaluation rule / grain | Evidence and required edge case |
| --- | --- | --- | --- |
| C01 | Duplicate invoice | Flag invoice members of groups sharing vendor + normalized invoice number + currency + gross within the dataset; group size > 1 | Member IDs and normalized key; legitimate same number across vendors passes |
| C02 | Shared vendor bank account | Flag active vendors sharing a nonempty bank token with another distinct active vendor at as-of date | Vendor IDs, safe token hash and historical state; missing tokens not evaluated |
| C03 | Incomplete vendor onboarding | Invoice fails if required onboarding approval/tax identity is absent before invoice posting | Vendor/onboarding events and required-field policy; approval after posting does not cure history |
| C04 | Invoice without authorized PO | Non-exempt posted invoice fails if any goods line lacks an approved prior PO-line reference | Invoice/PO/approval IDs and exemption category; approved non-PO categories pass |
| C05 | Three-way mismatch | For eligible goods invoices, fail if cumulative invoiced quantity/net goods amount through as-of exceeds approved PO or net received quantity/value beyond tolerances | Line-level PO/receipt/return/invoice aggregates; partial receipts within tolerance pass; tax/freight excluded; services not evaluated |
| C06 | Invoice unit-price variance | Eligible matched invoice fails when absolute relative unit-price variance from PO exceeds policy tolerance | Invoice and PO line prices/currency; zero PO price handled as explicit ineligibility, not division by zero |
| C07 | Payment before approval | Executed payment fails if an allocated invoice lacks required final approval at payment time | Payment/allocation/approval times; exact same timestamp follows explicit event sequence or is not evaluated if sequence unknown |
| C08 | Self approval | Invoice fails if requester/submitter and final approver have the same actor ID | Actor/event references; display-name similarity alone does not fail |
| C09 | Approval authority exceeded | Invoice fails if approving actor's effective authority is below gross amount or required approval tier is missing | Policy version, role history and gross; amount equal to authority passes |
| C10 | Split purchases | Fail stable vendor/requester/currency groups with at least two POs within fixed policy calendar buckets of W UTC days, each below approval threshold and total above it | Sorted group members, bucket origin/size and total; groups are disjoint; disclose cross-bucket evasion limitation |
| C11 | Late invoice payment | Fully settled invoice fails if final settlement date is later than due date + grace days | Allocation history and settlement date; partial unsettled invoices handled by C12 |
| C12 | Overdue open invoice | Invoice fails if positive outstanding amount exists after due date + grace as of the run | Outstanding calculation, due/as-of dates; exactly due plus grace passes |
| C13 | Overpayment | Invoice fails if net executed allocations exceed gross + absolute currency tolerance as of run | Executed/reversed allocation totals; pending/reversed payments excluded appropriately |
| C14 | Duplicate payment | Fail executed payment members sharing vendor/currency/amount and identical normalized allocation sets within policy calendar bucket | Payment IDs, allocation signature and time window; distinct valid partial allocations pass; disclose bucket-boundary limitation |
| C15 | Blocked vendor paid | Executed payment fails if vendor was blocked/inactive at payment time | Vendor event history and payment; later reactivation does not change result |
| C16 | Recent bank change before payment | Executed payment fails if unapproved bank change occurred in inclusive W-day interval ending at payment and matches destination | Safe account token, change/approval times; approved change passes |
| C17 | Weekend payment | Executed payment fails if weekday is in policy's non-working-day set and no recorded approved exception | Payment timestamp and exception reference; UTC initially, timezone recorded |
| C18 | High-value unusual payment | Executed payment fails if amount exceeds policy high-value threshold and vendor's prior-window amount percentile threshold; insufficient history not evaluated | Historical window, sample minimum and percentile method; current/future payment excluded from baseline |
| C19 | Vendor concentration | For each currency/business-unit scope, fail vendor if executed allocated spend share exceeds policy limit | Vendor numerator, total denominator, period; zero spend not evaluated |
| C20 | Transaction currency mismatch | Invoice fails if its currency differs from any referenced PO currency | Invoice/PO currency codes; initial product does not support FX matching; no-PO invoice handled by C04 |

Do not equate correlated exceptions with independent incidents. C01/C14 results flag every group member for traceability; reporting de-duplicates entity and group counts explicitly. C10/C14 use fixed buckets for deterministic, non-overlapping evidence; they are screening controls with a documented boundary blind spot, not complete collusion detection. Any future rolling-window variant must version its deduplication and overlap semantics.

## KRI contract

Unless stated otherwise, populations are posted invoices dated within the reporting period and ready snapshot, or executed payments dated within that period; histories needed for assessment may precede the period. Filter per currency and business unit. Evaluate selected matching control definitions against the same population/as-of scope. Percentages use distinct eligible evaluated entities and exclude errors/not-evaluated; disclose excluded counts and coverage next to the value. A zero denominator yields `not_available` with numerator/denominator, not zero percent. Amount-based indicators require complete financial inputs and expose limitations if coverage is incomplete. Risk bands are versioned policy thresholds, never invented traffic-light values.

| ID | KRI | Formula / unit and source |
| --- | --- | --- |
| K01 | Duplicate invoice rate | 100 × distinct C01 failed invoices / C01 evaluated invoices (%) |
| K02 | Shared-bank vendor rate | 100 × distinct C02 failed active vendors / C02 evaluated active vendors (%) at as-of |
| K03 | Incomplete onboarding rate | 100 × C03 failed invoices / C03 evaluated invoices (%) |
| K04 | Unauthorized/no-PO rate | 100 × C04 failed non-exempt invoices / C04 evaluated non-exempt invoices (%) |
| K05 | Three-way mismatch rate | 100 × C05 failed eligible invoices / C05 evaluated eligible invoices (%) |
| K06 | Unit-price variance rate | 100 × C06 failed invoices / C06 evaluated invoices (%) |
| K07 | Pre-approval payment rate | 100 × C07 failed payments / C07 evaluated payments (%) |
| K08 | Self-approval rate | 100 × C08 failed invoices / C08 evaluated invoices (%) |
| K09 | Authority breach rate | 100 × C09 failed invoices / C09 evaluated invoices (%) |
| K10 | Suspected split-purchase rate | 100 × distinct POs in C10 failed groups / distinct POs in evaluated C10 groups (%) |
| K11 | Late settlement rate | 100 × C11 failed fully settled invoices / C11 evaluated fully settled invoices (%) |
| K12 | Overdue outstanding exposure | Sum(max(gross − net executed allocations, 0)) for C12 failed invoices (currency amount); show source population and evaluated coverage |
| K13 | Overpayment exposure | Sum(max(net executed allocations − gross, 0)) for C13 failed invoices (currency amount); do not count full invoice value |
| K14 | Blocked-vendor payment rate | 100 × C15 failed executed payments / C15 evaluated executed payments (%) |
| K15 | Top-five vendor concentration | 100 × allocated spend to five largest vendors / total executed allocated spend (%) per currency and business-unit period; if fewer than five vendors, disclose count |

K15 uses the same allocation population as C19 but measures top-five concentration rather than breach rate. Risk prioritization may display these KRIs beside ML scores; it may not present them as calibrated fraud probabilities or financial losses. Exposure is not proven loss, savings or recoverable value.

## Executable RC registry

The user-specified RC-001–RC-020 catalog is now implemented in [RISK_CONTROL_MATRIX.md](audit/RISK_CONTROL_MATRIX.md), with all metadata and actual eligibility/coverage boundaries. It is authoritative for the implemented slice; the original C01–C20 design above remains a planning record and must not be treated as a matching implementation ID inventory. See [policy KRI-1](../KPI_DICTIONARY.md) for the implemented period definitions and limitations. [Execution contracts](controls.md) and [measurement limits](verification-controls.md) describe actual behavior.
