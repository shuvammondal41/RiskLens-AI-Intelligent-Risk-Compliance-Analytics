# Synthetic portfolio demonstration

This is a public-safe design for a read-only walkthrough. Only local verification has taken place. No credentials, AI providers, database or running API are required. Production release remains on HOLD.

![Portfolio desktop overview](../screenshots/portfolio.png)

[Mobile screenshot](../screenshots/portfolio-mobile.png) · [Local build and preview](../operations/VERCEL_DEPLOYMENT.md) · [Test results](../operations/DEPLOYMENT_CHECKLIST.md)

## Walkthrough

| Route | Try it |
|---|---|
| `/` | Switch department or select a ranking bar. Change the monthly measure, inspect a bar, then select a cell on the missing-order heatmap. The ranking retains the all-department comparator. |
| `/transactions` | Search an invoice or vendor alias, filter by month and order status, sort and open the evidence drawer. The sample includes order values, receipt dates, decisions and allocation amounts. |
| `/controls` | Filter 20 persisted controls by severity. Open RC-003 to review examples. Inspect the 15 full-year KRIs below the control results. |
| `/evaluation` | Compare four chronological holdout results and inspect offline retrieval quality. Generated answers remain unmeasured. |
| `/audit` | Read the illustrative finding, management response and remediation plan. Download the separate two-page synthetic audit PDF. |

The heatmap counts missing purchase orders by month and department. Color bands communicate review volume. They do not score inherent risk. A missing order is a control exception requiring investigation. The independent Q1 PDF refers to three posted sample invoices and a draft finding with closure evidence pending. Do not add those sample amounts to the 100,000-invoice total.

## Rebuild data only from verified inputs

The checked-in [snapshot](../../frontend/portfolio/snapshot.json) suffices for hosting. To reproduce it, follow the [audit setup and generation instructions](../release/README.md) from the repository root with the locked Python environment and run the following against the matching operational export.

```sh
PYTHONPATH=backend .venv/bin/python infra/portfolio/export.py reports/generated/release-source
git diff --exit-code -- frontend/portfolio/snapshot.json
npm run build:portfolio
```

The exporter checks the synthetic marker, dataset, operational file digests, combined control and ML source checksums, invoice uniqueness, total, missing-order count and pinned report hash. A differing source stops export. New data requires an independent source review and reconciliation before changing those inputs. The published file has 120 aggregate cells and 221 examples, taking the first available record per department, month and linked/missing state. This intentionally overrepresents exceptions. Only aggregate cells supply dashboard totals.

Money uses integer ten-thousandths of USD so split payments retain fractional cents. The ledger reconciled to USD 3,368,588,825.8500 and 312 missing orders. No source UUIDs, supplier names, employee identities, bank data, raw uploads or ground truth are published. Detail references are local aliases. Control counts and indicators come from [scale evidence](../release/scale.json), model and retrieval results from [evaluation evidence](../release/evidence.json), and audit text from the [sample report](../../reports/generated/sample_executive_audit.pdf).

## Isolation

`npm run build:portfolio` explicitly selects a separate entry point. The shared tables, drawers, panels and fields use no live session. The portfolio contains no sign-in, administrator, upload, mutation, job execution or model inference path. URL parameters only control local filtering. Application routes, FastAPI authentication and RBAC remain independent. No demo flag grants access to the API. Every emitted byte should be treated as public even when its UI is hidden. The build checks emitted assets and known sensitive markers. Repeat manual review and secret scanning for each new snapshot.
