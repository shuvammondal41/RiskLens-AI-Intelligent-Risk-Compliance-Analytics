# RiskLens AI documentation

[Project overview](../README.md) · [Read-only demo](portfolio/PORTFOLIO_DEMO.md) · [Local development](development.md) · [Release status](../RELEASE_READINESS.md)

## Start with an audit question

| I want to… | Read | Inspect |
|---|---|---|
| Trace a payment without a purchase order | [Case study](audit/CONSULTING_CASE_STUDY.md) | [Control matrix](audit/RISK_CONTROL_MATRIX.md) and [SQL reference checks](../tests/control_reference.py) |
| Understand what the dashboard counts | [KRI dictionary](../KPI_DICTIONARY.md) | [Reconciled totals](../PROJECT_METRICS.md) |
| Review a finding and its closure evidence | [Audit workflow](audit/AUDIT_WORKFLOW.md) | [Sample PDF](../reports/generated/sample_executive_audit.pdf) and [reporting guide](audit/REPORTING_GUIDE.md) |
| Assess likelihood, impact and residual risk | [Risk methodology](audit/RISK_METHODOLOGY.md) | [Risk register contract](enterprise-risk.md) |
| Review a model or policy citation | [Model card](evaluation/MODEL_CARD.md) and [policy search](evaluation/COMPLIANCE_COPILOT.md) | [Model evaluation](evaluation/ML_MODEL_EVALUATION.md), [retrieval evaluation](evaluation/RAG_EVALUATION.md) and [governance](evaluation/AI_GOVERNANCE.md) |

## Build and verify

| Area | Guides |
|---|---|
| Application | [Architecture](engineering/ARCHITECTURE.md) · [Browser workspace](application-shell.md) · [Authentication](authentication-api.md) · [API and database inventory](release/inventory.md) |
| Data | [Synthetic generation](engineering/DATA_GENERATION.md) · [Validation](engineering/DATA_QUALITY.md) · [Schema](engineering/DATABASE_SCHEMA.md) · [Data dictionary](../DATA_DICTIONARY.md) |
| Testing | [Test strategy](testing-strategy.md) · [Test report](../TEST_REPORT.md) · [Reproduce the audit](release/README.md) · [Performance](release/PERFORMANCE_REPORT.md) |
| Security | [Threat model and role matrix](../SECURITY.md) · [Security review](release/SECURITY_REVIEW.md) · [Final audit](release/FINAL_AUDIT_REPORT.md) |
| Operations | [Local and hosted layouts](operations/DEPLOYMENT.md) · [Backup and recovery](operations/OPERATIONS.md) · [Deployment checklist](operations/DEPLOYMENT_CHECKLIST.md) |
| Portfolio | [Demo script](portfolio/DEMO_SCRIPT.md) · [Vercel settings](operations/VERCEL_DEPLOYMENT.md) · [Render feasibility](operations/RENDER_DEPLOYMENT.md) · [Power BI setup](audit/POWER_BI_GUIDE.md) |
| Project history | [Requirements](engineering/REQUIREMENTS.md) · [Plan](engineering/PROJECT_PLAN.md) · [Decisions](engineering/DECISIONS.md) · [Earlier measurements](metrics-history.md) |

## Which dataset am I looking at?

- **100,000 invoices** underpin the benchmark and dashboard aggregates. The read-only explorer shows 221 selected examples, with exceptions deliberately overrepresented.
- **120 invoices** power the local demonstration in the setup guide. The walkthrough provides an alternative seed for a reproducible missing-order investigation.
- **Three invoices** appear in the separate sample audit PDF. Its finding illustrates the reporting format.

Earlier verification notes describe the specific code and datasets available at the time. Use the [release assessment](../RELEASE_READINESS.md) for the current decision and [reproduction instructions](release/README.md) for the historical benchmark.
