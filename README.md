# RiskLens AI

Current verification for schema revision 0015 is in [Test report](TEST_REPORT.md), [Performance report](PERFORMANCE_REPORT.md) and [Security review](SECURITY_REVIEW.md). Earlier milestone notes below describe the environment at the time of each run.

AI-Powered Enterprise Risk, Internal Audit & Compliance Intelligence Platform.

The [application shell](docs/application-shell.md) connects 16 permission-aware destinations across reporting, risk, audit, compliance and administration. The frontend now includes scoped transaction search and details, control execution, data quality staging, risk and audit forms, remediation review, document ingestion, model governance actions, user administration and Copilot history. [Frontend workflow verification](docs/verification-frontend-workflows.md) records tested behavior and remaining acceptance gates.

![Executive Dashboard with synthetic browser fixtures](docs/screenshots/dashboard-fixture.png)

**Preview with synthetic test data.** [Mobile](docs/screenshots/mobile-fixture.png) · [Dark theme](docs/screenshots/dashboard-dark-fixture.png) · [Sign in](docs/screenshots/sign-in.png) · [Verification and limitations](docs/verification-shell.md)

The production frontend uses scoped APIs. The QA review exercised signed requests and three browser journeys against a real disposable PostgreSQL database. See [data generation](docs/verification-generation.md) and [database verification](docs/verification-database.md) for the limits of the financial data evidence.

RiskLens AI will demonstrate how a risk and compliance analyst investigates the procure-to-pay lifecycle: vendor onboarding, purchase orders, goods receipts, invoices, approvals, and payments. Planned capabilities combine deterministic financial controls, key risk indicators (KRIs), anomaly detection, evidence-backed policy retrieval, and human-reviewed audit findings.

This independent portfolio project targets the skills relevant to a PwC Senior Analyst – Risk & Compliance role. It has no PwC affiliation and provides neither audit assurance nor legal or regulatory certification.

## Development targets

| Deliverable | Target | Verified result |
| --- | ---: | --- |
| Synthetic posted invoice transactions | 100,000 | 100,000 ingested and reconciled in PostgreSQL |
| Automated controls | 20 | 20 executed and reconciled through the PostgreSQL control worker |
| Defined and computed KRIs | 15 | Not measured |
| Meaningful business API endpoints | 25 or more | Not measured |
| Access roles | 4 | Four roles exercised in signed-session and permission tests |
| Automated tests | 50 or more | 1,069 passed in the QA run. [Test report](TEST_REPORT.md) |
| RAG evaluation questions | 30 | 64 split-benchmark questions (32 development / 32 final); offline evaluation only |

Counts alone do not establish quality. [PROJECT_METRICS.md](PROJECT_METRICS.md) defines evidence and counting rules.

## Intended stack

- React, TypeScript, Vite, Tailwind CSS, shadcn/ui, TanStack Query, TanStack Table, Recharts.
- Python, FastAPI, SQLAlchemy, Alembic, Pydantic; PostgreSQL with pgvector.
- Pandas, NumPy, Scikit-learn, XGBoost, SHAP; MLflow for experiment and model governance evidence.
- Configurable Gemini or OpenAI generation and embeddings, RAG, permission-filtered vector retrieval.
- JWT, RBAC, scrypt password hashing, audit events; PyTest, Vitest, Playwright; Docker Compose and GitHub Actions.

React/Router/Query, Tailwind/shadcn configuration and frontend testing are installed with exact dependency versions and a root npm workspace lockfile. Python dependencies are pinned in pyproject.toml and resolved with uv.lock. Scientific baseline research and ML candidate source now exist; full ML execution, RAG and identity acceptance remain open. See [development commands](docs/development.md) and [PROJECT_PLAN.md](PROJECT_PLAN.md).

## Repository organization

```text
risklens-ai/
├── AGENTS.md                 # permanent engineering rules
├── PROJECT_PLAN.md           # phased acceptance gates
├── ARCHITECTURE.md           # components, workflows, boundaries
├── REQUIREMENTS.md           # functional and nonfunctional contracts
├── DECISIONS.md              # decision history
├── PROJECT_METRICS.md        # evidence ledger, initially unmeasured
├── SECURITY.md               # security design and threat model
├── pyproject.toml            # Python 3.12 backend/dev pins and check configuration
├── package-lock.json         # resolved frontend workspace dependency graph
├── docker-compose.yml        # PostgreSQL, migration task, API, frontend
├── frontend/src/             # authenticated shell, design system, views and API clients
├── backend/app/              # API factory, settings, sessions, health and ready
├── backend/alembic/          # vector baseline, frozen 40-table schema and role seed
├── data_generation/          # seeded generator, isolated labels, CLI and batch loader
├── ml/                       # training, evaluation, feature definitions
├── rag/                      # ingestion, retrieval, provider integration, evaluations
├── tests/{backend,frontend,e2e}/
├── data/{raw,processed}/      # ignored generated payloads
├── reports/{templates,generated}/
├── docs/                     # contracts, catalogs, testing and environment record
├── infra/                    # safe local credential generation and DB bootstrap
└── .github/workflows/        # CI definition; not executed in this session
```

Unimplemented module directories retain .gitkeep placeholders. Runtime artifacts, credentials, model binaries, and generated financial records are excluded from source control. Local Git is initialized; no commit or external publication has been created.

## Start from a fresh checkout

Install Docker with Compose v2, then run the following from the repository root.

```sh
python3 infra/create_env.py
docker compose up --build --wait --wait-timeout 180
```

The credential command creates a private .env and refuses to overwrite one. Compose runs the database migration before starting the API and serves the compiled frontend at <http://localhost:5173>. Follow [Deployment](DEPLOYMENT.md) to create synthetic demo accounts and generate a dataset. Use [Operations](OPERATIONS.md) for HTTPS production setup references, migration checks, logs, backups and restore drills.

Database contracts: [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md), [DATA_DICTIONARY.md](DATA_DICTIONARY.md), [complete Mermaid ER source](docs/database-er.mmd). Other contracts: [controls and KRIs](docs/control-catalog.md), [API](docs/api-contract.md), [testing strategy](docs/testing-strategy.md). Existing sibling projects are outside this repository's scope.

Synthetic data commands and assumptions: [DATA_GENERATION.md](DATA_GENERATION.md). After installing `.[data]`, use `.venv/bin/python -m data_generation generate`. Full generation requires real Faker; the CLI reports missing dependencies instead of substituting unverified output. All generated records are synthetic and do not represent a real client or organization.

Automated controls: [risk-control matrix](RISK_CONTROL_MATRIX.md), [execution/API/worker commands](docs/controls.md), and [measured control evaluation](docs/verification-controls.md). Business endpoints currently deny access until the planned authentication layer supplies a trusted identity. Human review is required for all investigative conclusions.

Data governance: [CSV/XLSX staging, 18 rules, scores, review and sample workflow](DATA_QUALITY.md). [Measured offline results](docs/verification-data-quality.md) cover the bounded parser/validator; PostgreSQL persistence and authorized HTTP acceptance remain open. Migration head is 0012; later schema/runtime gates remain open.

ML: [model card](MODEL_CARD.md), [actual baseline evaluation and candidate blockers](ML_MODEL_EVALUATION.md), [training/scoring/registration commands and seven API paths](docs/ml-development.md). On 10,221 mature held-out synthetic invoice records, the amount baseline measured precision 12.30%, recall 34.87%, F1 18.18%. Candidate models/SHAP/MLflow could not run because dependency installation failed DNS. No model is approved or deployed; synthetic results do not establish real-world fraud detection. Migration source head is 0007.

Enterprise risk: [illustrative methodology](RISK_METHODOLOGY.md), [register/workflow API commands](docs/enterprise-risk.md), and [actual verification](docs/verification-enterprise-risk.md). Source migration head 0008 extends existing risk models with preserved policies, assessments, evidence and change logs, independent review, configurable appetite/severity and a 5×5 heatmap. This is not an official PwC scoring methodology or a framework-conformance claim; database/authenticated API acceptance remains open.

Internal audit: [end-to-end workflow and Mermaid diagrams](AUDIT_WORKFLOW.md), [API contract](docs/audit-api.md), [actual verification](docs/verification-audit-workflow.md). Two seeded synthetic engagement plans and executed control-to-closure domain guards are available through the sample CLI. Twenty audit method/path definitions, attachments, responses/tasks and review history are source implemented; PostgreSQL/authenticated HTTP acceptance remains open. Current readiness/migration head is 0009.

## Accounts and authorization

Demo accounts require an explicit seed and are accepted only in development. Production uses the first-administrator bootstrap with a private password prompt and a configured HTTPS origin. See [Deployment](DEPLOYMENT.md), [security model](SECURITY.md) and [authentication API](docs/authentication-api.md).

## Compliance Copilot

Open `/copilot` after signing in to research authorized policies, select versions/tasks and inspect source excerpts. Offline mode is the default and explicitly returns retrieved excerpts rather than generated conclusions. External Gemini/OpenAI operation requires server-side configuration, request consent and approved non-restricted documents. No provider keys or successful AI responses are embedded in the frontend.

[Architecture, API, secure upload/indexing walkthrough and original-policy seed](COMPLIANCE_COPILOT.md) · [Actual verification and limits](docs/verification-copilot.md). Ten original synthetic policies are in data/policies/. Run `PYTHONPATH=backend .venv/bin/python -m rag.demo --question 'What purchase order approval is required?' --output reports/generated/my-demo.json` for a real local retrieval-only demonstration without a backend, database or API key. Full backend/PDF/provider/migration/type-check acceptance remains open.

## Compliance Copilot benchmark

[RAG_EVALUATION.md](RAG_EVALUATION.md) contains executable commands, exact-source annotations, metric definitions, measured results and the human-review rubric. The final offline run measured macro recall@6 82.67% and fixed-slot precision@6 24%; prompt-input blocking was 1/2. Generated-answer quality remains unmeasured; no external model was called.

## AI model governance

[AI_GOVERNANCE.md](AI_GOVERNANCE.md) covers the NIST-inspired ownership/card/lifecycle review module, AI risks/incidents, feature PSI and human anomaly review. Three additive schema tables and thirteen API contracts are authored; full backend/SQL/type acceptance remains open. The measured synthetic drift demo flagged both deliberately shifted features, with performance degradation explicitly unmeasured. [Model card template](reports/templates/model-card.md); [verification](docs/verification-ai-governance.md).

Client reporting: [REPORTING_GUIDE.md](REPORTING_GUIDE.md) documents scoped PDF/CSV/Excel downloads and a reproducible synthetic executive audit sample. [POWER_BI_GUIDE.md](POWER_BI_GUIDE.md) documents the five analytical SQL views, star schema, DAX and refresh design. No native Power BI report file is claimed.
