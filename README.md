# RiskLens AI

**Procure-to-pay analytics and internal audit** · Python · FastAPI · PostgreSQL · React · TypeScript

RiskLens AI helps an auditor investigate why an invoice was paid, what evidence supports it and who reviewed the exception. It links purchase orders, receipts, approvals and payments, then tracks findings through independent review.

**[Open live demo](https://risklens-ai-portfolio.vercel.app/)** · [Run locally](#run-the-read-only-demo) · [Audit case study](docs/audit/CONSULTING_CASE_STUDY.md) · [Sample audit PDF](reports/generated/sample_executive_audit.pdf) · [Benchmarks](PROJECT_METRICS.md) · [Documentation](docs/README.md)

[![RiskLens AI dashboard with invoice totals, monthly trends and missing orders by department](docs/screenshots/portfolio.png)](https://risklens-ai-portfolio.vercel.app/)

*The read-only demo opens without a login and covers 100,000 synthetic invoices across 10 departments. The transaction explorer contains 221 selected examples.* [Mobile view](docs/screenshots/portfolio-mobile.png)

## Run the read-only demo

Use Node.js 24 and npm. The demo runs from a bundled snapshot, with no database, login or AI service required.

```sh
git clone https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics.git risklens-ai
cd risklens-ai
npm ci
npm run build:portfolio
node infra/portfolio/preview.mjs
```

Open [localhost on port 4186](http://127.0.0.1:4186). Stop the preview with **Ctrl+C**.

### Investigate an approved invoice with no purchase order

1. In **Overview**, select **D08** in **December** on the purchase order heatmap. Ten invoices in that department and month lack a linked order.
2. In **Transactions**, inspect **INV-0166**. The invoice shows an approval and a **$2,706.84** payment allocation. The purchase order field reads **Missing · RC-003**.
3. In **Controls**, open **RC-003**. The full year has **312** missing orders. The explorer deliberately samples exceptions, so use the dashboard for population rates.
4. Decide what to request from procurement. A documented exemption could explain the payment. A missing link alone cannot establish an unauthorized purchase.

The **Audit** tab illustrates how to document a finding and a remediation plan using a separate three-invoice example. [Full walkthrough](docs/portfolio/PORTFOLIO_DEMO.md)

## What the benchmark measured

The [December 2026 audit](docs/release/FINAL_AUDIT_REPORT.md) used fictional records from the 2025 reporting period. The invoice population reconciled to **$3,368,588,825.85** across the source export, PostgreSQL, dashboard and parsed report.

| Question | Result | Interpretation |
|---|---|---|
| Did the control engine agree with independent SQL checks? | **20 controls**, **7,175** matching rule and record pairs | All persisted exception sets agreed with the reference queries. |
| How well did the rules detect injected scenarios? | **97.13% precision**, **97.93% recall** | Pooled across 16 controls with labelled scenarios. This comparison measures agreement with synthetic labels. |
| How much was flagged for review? | **7,881** distinct obligations worth **$71.67M** | Gross invoice and expense amounts after deduplication. Actual losses and recoveries are unknown. |
| Can the model prioritize investigations? | XGBoost found **266 of 480** positives on a chronological holdout | **84.71% precision**, **55.42% recall**. The 214 misses make human review essential. |
| Can reviewers trace policy excerpts? | **52 of 52** references traced to a source, **36** were relevant | The evaluation covered offline retrieval. Generated answer quality remains unmeasured. |

The [application test report](TEST_REPORT.md) records 1,126 passes. [Six additional browser tests](docs/operations/DEPLOYMENT_CHECKLIST.md) cover the standalone portfolio. These are historical runs at [e5b7412](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/commit/e5b7412f89d55340c1e64d2e67dc44b0805c2aef). See [GitHub Actions](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/workflows/ci.yml) for current checks.

## How the full application works

The authenticated workspace adds four roles, 15 key risk indicators, control execution, policy search and evidence review. A separate reviewer verifies corrective actions before closing a finding.

```mermaid
flowchart TD
    UI["React workspace"] --> API["FastAPI with role and record checks"]
    API --> DB[("PostgreSQL and pgvector")]
    API --> Policy["Authorized policy excerpts"]
    API --> Reports["Audit reports and exports"]
    DB <--> Worker["Control and scoring workers"]
    Worker --> Models["Approved model artifacts"]
    Seeds["Synthetic transaction generator"] --> DB
```

[System design](docs/engineering/ARCHITECTURE.md) · [Control matrix](docs/audit/RISK_CONTROL_MATRIX.md) · [Indicator definitions](KPI_DICTIONARY.md) · [API and schema inventory](docs/release/inventory.md)

<details>
<summary>View the authenticated workspace with a 120-invoice local dataset</summary>

![Executive dashboard after a control run](docs/screenshots/executive.png)

[Transactions](docs/screenshots/transactions.png) · [Exception evidence](docs/screenshots/control-evidence.png) · [Policy research](docs/screenshots/policy.png)

</details>

## Start a local demonstration

**Production release remains on hold.** Use an isolated environment and synthetic data only. The [security review](docs/release/SECURITY_REVIEW.md) and [release assessment](RELEASE_READINESS.md) document the open container findings and deployment checks.

For the authenticated application, use a fresh checkout, Python 3 and Docker with Compose and BuildKit. From the repository root, run the following once.

```sh
python3 infra/create_env.py
docker compose up --build --wait --wait-timeout 180
docker compose exec backend python -m app.modules.identity.seed --demo --credentials-file /tmp/risklens-demo.json
(umask 077; set -C; docker compose exec -T backend cat /tmp/risklens-demo.json > .demo-credentials.json)
docker compose exec backend python -m data_generation generate --transactions 120 --departments 2 --employees 12 --vendors 20 --insert-db --output /tmp/risklens-demo-dataset
```

Open [the workspace](http://localhost:5173) with the administrator account in the private `.demo-credentials.json` file. Select calendar year 2025. Keep credentials and `.env` local. Run `docker compose down` to stop services and retain the database volume.

For the [five-minute audit walkthrough](docs/portfolio/DEMO_SCRIPT.md), substitute its generation command for the final command above. Use only one seed per fresh demonstration database.

### Native test environment

For a disposable test run on a platform supported by pgserver, use Python 3.12, uv and Playwright Chromium. This starts a local database and the application, exercises browser journeys and shuts them down. See [system prerequisites](docs/release/README.md#collect-a-new-run) for macOS OpenMP setup.

```sh
uv sync --locked --all-extras --python 3.12.13
uv pip install --python .venv/bin/python pgserver==0.1.4
npm ci
npm run build
npx playwright install chromium
.venv/bin/python tests/local_qa.py live
```

## Verification

From the repository root, after installing npm dependencies and stopping any preview server, run the frontend checks.

```sh
npm run lint
npm test
npm run build
npm run build:portfolio
npx playwright install chromium
npm run test:portfolio
```

For Python, database and live browser checks, see the [development guide](docs/development.md) and [reproduction instructions](docs/release/README.md). The [documentation index](docs/README.md) maps each workflow to its implementation and evidence.

RiskLens AI is an independent portfolio project. All records are fictional. Only the static demo is public. The full application remains on hold for production. No client engagement or compliance certification is claimed.
