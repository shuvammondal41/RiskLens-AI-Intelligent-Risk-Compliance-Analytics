# RiskLens AI

**A synthetic procure-to-pay audit workbench for risk and compliance analysts.** Trace a posted invoice to its purchase order, receipt, approval and settlement. Investigate a control exception, check the policy text and follow a finding through independent remediation review.

[Final audit](FINAL_AUDIT_REPORT.md) · [Release decision](RELEASE_READINESS.md) · [Verified metrics](PROJECT_METRICS.md) · [Five-minute demo](DEMO_SCRIPT.md) · [Consulting case study](CONSULTING_CASE_STUDY.md) · [Interview guide](INTERVIEW_PREPARATION.md) · [CV bullets](CV_BULLETS.md)

## Read-only portfolio · ₹0 hosting target

**Production remains on HOLD.** The portfolio is a separate static build with synthetic records. No API, login, environment variables or external AI account are required. No hosted deployment is claimed.

```sh
npm ci
npm run build:portfolio
node infra/portfolio/preview.mjs
```

Open http://127.0.0.1:4186 and inspect the dashboard, transaction evidence, controls, AI evaluation and audit report. Stop the preview before running `npm run test:portfolio`. The original `npm run build` still produces the authenticated frontend.

[Walkthrough and screenshots](PORTFOLIO_DEMO.md) · [Vercel settings](VERCEL_DEPLOYMENT.md) · [Render feasibility](RENDER_DEPLOYMENT.md) · [Deployment checklist and tests](DEPLOYMENT_CHECKLIST.md)

## Authenticated application

![Executive dashboard after a live missing-order run](docs/screenshots/executive.png)

The screenshots show the compiled frontend connected to an isolated PostgreSQL database seeded with **120 synthetic invoices**. The larger evaluation below used separate records. Unavailable values indicate missing evidence or role restrictions.

## Verified results

| Audit question | Observed outcome |
|---|---|
| Does the population reconcile? | 100,000 posted headers, USD 3,368,588,825.8500. The CSV, database, dashboard and parsed PDF agreed. |
| Which records need investigation? | All 20 published controls matched 7,175 rule-target pairs in separate SQL checks. The gross investigation population covered 7,881 obligations. |
| How complete is testing? | All 20 rules had evaluable records. Precision was 97.13% and recall 97.93% across the 16 synthetic recipe mappings. See [15 separate risk indicators](KPI_DICTIONARY.md). |
| How useful is the model? | XGBoost identified 266 of 480 held-out positives with 48 additional alerts. Recall of 55.42% limits use to triage. |
| Can the search results be trusted? | The v1 regression set produced 52 verified excerpt references, of which 36 met the relevance criterion. Generated answer quality remains unmeasured. |
| What ran successfully? | 1,013 Pytest, 83 Vitest and 30 Playwright cases passed. Twelve browser journeys used the compiled app, live API and PostgreSQL. |

[Evidence and reproduction](docs/release/README.md) · [Tests](TEST_REPORT.md) · [Performance](PERFORMANCE_REPORT.md) · [Security](SECURITY_REVIEW.md)

## Start a local demonstration

Use a fresh checkout with Docker Engine, the Docker Compose plugin, BuildKit and Python 3. Run the commands from the repository root. The environment generator creates private random credentials. Keep the resulting files local.

If an existing private development `.env` lacks `AUTH_SIGNING_KEY`, use `python3 infra/create_env.py --add-auth-key` in place of the first command below. This preserves existing database credentials. Verify with `docker compose config --quiet`.

```sh
python3 infra/create_env.py
docker compose up --build --wait --wait-timeout 180
docker compose exec backend python -m app.modules.identity.seed --demo --credentials-file /tmp/risklens-demo.json
(umask 077; set -C; docker compose exec -T backend cat /tmp/risklens-demo.json > .demo-credentials.json)
docker compose exec backend python -m data_generation generate --transactions 120 --departments 2 --employees 12 --vendors 20 --insert-db --output /tmp/risklens-demo-dataset
```

Open [the local workspace](http://localhost:5173) and use the synthetic administrator record from the private file. The default generation window is calendar 2025. The [demo script](DEMO_SCRIPT.md) gives an alternative seed for the exact three-exception walkthrough plus policy indexing. Use only one seed for that walkthrough. Migrations run through the one-shot migrate service. Run `docker compose down` to stop the stack while retaining its volume.

**Verified native alternative** with Python 3.12.13, uv, Node, npm, Chrome and a pgserver wheel for your platform. This starts a temporary application, exercises it and shuts it down.

```sh
uv sync --locked --all-extras --python 3.12.13
uv pip install --python .venv/bin/python pgserver==0.1.4
npm ci
npm run build
PLAYWRIGHT_CHANNEL=chrome .venv/bin/python tests/local_qa.py live
.venv/bin/python scripts/collect_metrics.py
```

The release check used a clean source export with cached dependencies and fresh installs. See [macOS OpenMP setup and full commands](docs/release/README.md). The [current review](REVIEW_REPORT.md) also built and exercised both Compose layouts on loopback with PostgreSQL 17.12. **Release is blocked** by unresolved image findings and missing acceptance evidence. Use a disposable synthetic database. Verify extension compatibility before upgrading older installations. [Deployment](DEPLOYMENT.md) covers AWS-compatible hosting, secrets, migrations and low-cost demonstrations. [Operations](OPERATIONS.md) covers backup, restore and rollback.

## Architecture

```mermaid
flowchart LR
  UI[React and TypeScript] --> Edge[Same-origin nginx]
  Edge --> API[FastAPI and Pydantic]
  API --> Auth[Session, role and object checks]
  Auth --> Domain[Financial, audit and risk services]
  Domain --> DB[(PostgreSQL and pgvector)]
  DB <--> Worker[Control and scoring workers]
  Worker --> Model[Read-only approved artifacts]
  Domain --> Search[Authorized policy retrieval]
  Domain --> Out[PDF, CSV and XLSX]
  DB --> Views[Read-only analytical views]
```

```mermaid
flowchart TD
  Seed[Deterministic synthetic generation] --> Facts[Operational records]
  Seed --> Labels[Separate scenario labels]
  Facts --> Source[Checksummed CSV snapshot]
  Source --> Persist[Validated database load]
  Persist --> Queue[Scoped control run]
  Queue --> Evidence[Exception evidence]
  Evidence --> Human[Human review]
  Human --> Finding[Audit finding]
  Finding --> Action[Response and action plan]
  Action --> Verify[Independent verification]
  Source --> Features[Point-in-time features]
  Features --> Evaluate[Chronological research evaluation]
  Labels --> Evaluate
  Evaluate --> Gate[Model governance review]
```

[System design](ARCHITECTURE.md) · [Database](DATABASE_SCHEMA.md) · [Schema and all route grants](docs/release/inventory.md) · [Data generation](DATA_GENERATION.md)

## Analyst workflows

| Area | What to inspect |
|---|---|
| Financial monitoring | Server-paged transaction search, filters, related records and exception evidence. [Control matrix](RISK_CONTROL_MATRIX.md) and [KPI definitions](KPI_DICTIONARY.md) explain the units. |
| Data quality and risk | Upload validation, rejected rows and lineage, register edits, immutable assessments, heatmap and appetite decisions. [Quality](DATA_QUALITY.md) · [Methodology](RISK_METHODOLOGY.md) |
| Audit and remediation | Engagements, findings, evidence, management responses, assigned actions and independent closure decisions. [Workflow](AUDIT_WORKFLOW.md) |
| Policy research | Authorized documents, indexing, conversation history and attributed excerpts. [Copilot](COMPLIANCE_COPILOT.md) · [Benchmark](RAG_EVALUATION.md) |
| Anomalies and governance | Model cards, evaluation, drift evidence, controlled scoring and review. The demo has no pre-approved inference artifact. [Governance](AI_GOVERNANCE.md) |
| Reporting and administration | Scoped exports, queued Markdown and CSV snapshots, audit PDFs, analytical views, user management, audit logs and settings. [Reporting](REPORTING_GUIDE.md) · [Power BI guidance](POWER_BI_GUIDE.md) |

![Server-paged transactions in the live demo](docs/screenshots/transactions.png)

![Evidence attached to the completed control](docs/screenshots/control-evidence.png)

![Offline policy evidence and a source excerpt](docs/screenshots/policy.png)

## Use and limitations

This independent portfolio project uses fictional records. A signal requires investigation. Gross exposure is neither expected loss nor verified savings. Historical source identities and bank tokens are synthetic. One critical and 130 high image findings block production. ML training uses synthetic proxies and a simulated maturity delay. Offline policy search can retrieve irrelevant passages. Assisted responses expose verified quotations only. Production data review, external provider assessment, sustained load testing and deployment verification remain open. No client engagement, PwC affiliation, compliance certification or native Power BI file is claimed.
