# Executable inventory

## Workspace navigation

- Executive Dashboard — `/`
- Transactions — `/transactions`
- Anomaly Detection — `/anomalies`
- Internal Controls — `/controls`
- Data Quality — `/data-quality`
- Risk Register — `/risks`
- Risk Heatmap — `/heatmap`
- Audit Management — `/audits`
- Remediation — `/remediation`
- Compliance Copilot — `/copilot`
- Documents — `/documents`
- AI Governance — `/ai-governance`
- Reports — `/reports`
- Users — `/users`
- Audit Logs — `/audit-logs`
- Settings — `/settings`

Sign-in and system status are separate shell pages. Access also depends on object scope and workflow state.

## OpenAPI and route grants

| Method | Path | Route roles or boundary |
|---|---|---|
| POST | `/api/v1/anomalies/batch` | admin, analyst |
| GET | `/api/v1/anomalies/models/{version_id}/evaluation` | admin, auditor |
| GET | `/api/v1/anomalies/runs` | admin, analyst, auditor |
| GET | `/api/v1/anomalies/runs/{run_id}` | admin, analyst, auditor |
| GET | `/api/v1/anomalies/runs/{run_id}/explanations` | admin, analyst, auditor |
| GET | `/api/v1/anomalies/runs/{run_id}/invoices/{invoice_id}/reviews` | admin, analyst, auditor |
| POST | `/api/v1/anomalies/runs/{run_id}/invoices/{invoice_id}/reviews` | auditor |
| POST | `/api/v1/anomalies/score` | admin, analyst |
| GET | `/api/v1/audit-logs` | admin |
| GET | `/api/v1/audits/engagements` | admin, analyst, auditor |
| POST | `/api/v1/audits/engagements` | admin, auditor |
| GET | `/api/v1/audits/engagements/{engagement_id}` | admin, analyst, auditor |
| POST | `/api/v1/audits/engagements/{engagement_id}/actions` | admin, auditor |
| POST | `/api/v1/audits/engagements/{engagement_id}/findings` | auditor |
| GET | `/api/v1/audits/engagements/{engagement_id}/findings` | admin, analyst, auditor |
| GET | `/api/v1/audits/engagements/{engagement_id}/history` | admin, analyst, auditor |
| PUT | `/api/v1/audits/findings/{finding_id}` | auditor |
| GET | `/api/v1/audits/findings/{finding_id}` | admin, analyst, auditor |
| POST | `/api/v1/audits/findings/{finding_id}/actions` | analyst, auditor |
| GET | `/api/v1/audits/findings/{finding_id}/evidence` | admin, analyst, auditor |
| POST | `/api/v1/audits/findings/{finding_id}/evidence` | analyst, auditor |
| GET | `/api/v1/audits/findings/{finding_id}/evidence/{evidence_id}/content` | admin, analyst, auditor |
| GET | `/api/v1/audits/findings/{finding_id}/history` | admin, analyst, auditor |
| GET | `/api/v1/audits/findings/{finding_id}/responses` | admin, analyst, auditor |
| POST | `/api/v1/audits/findings/{finding_id}/responses` | analyst |
| GET | `/api/v1/audits/findings/{finding_id}/tasks` | admin, analyst, auditor |
| POST | `/api/v1/audits/findings/{finding_id}/tasks` | analyst |
| POST | `/api/v1/audits/findings/{finding_id}/tasks/{task_id}/progress` | analyst |
| POST | `/api/v1/audits/findings/{finding_id}/tasks/{task_id}/verification` | auditor |
| GET | `/api/v1/audits/remediation` | admin, analyst, auditor |
| POST | `/api/v1/auth/login` | Session or operational endpoint |
| POST | `/api/v1/auth/logout` | Session or operational endpoint |
| GET | `/api/v1/auth/me` | admin, analyst, auditor, viewer |
| POST | `/api/v1/auth/refresh` | Session or operational endpoint |
| GET | `/api/v1/control-exceptions/{exception_id}/evidence` | admin, analyst, auditor |
| GET | `/api/v1/control-exceptions/{exception_id}/reviews` | admin, analyst, auditor |
| POST | `/api/v1/control-exceptions/{exception_id}/reviews` | auditor |
| POST | `/api/v1/control-runs` | admin, analyst |
| GET | `/api/v1/control-runs` | admin, analyst, auditor |
| GET | `/api/v1/control-runs/exposure` | admin, analyst, auditor |
| GET | `/api/v1/control-runs/{run_id}` | admin, analyst, auditor |
| GET | `/api/v1/control-runs/{run_id}/coverage` | admin, analyst, auditor |
| GET | `/api/v1/control-runs/{run_id}/results` | admin, analyst, auditor |
| POST | `/api/v1/control-runs/{run_id}/retry` | admin, analyst |
| GET | `/api/v1/controls` | admin, analyst, auditor |
| GET | `/api/v1/copilot/conversations` | admin, analyst, auditor |
| GET | `/api/v1/copilot/conversations/{conversation_id}` | admin, analyst, auditor |
| POST | `/api/v1/copilot/documents` | admin |
| GET | `/api/v1/copilot/documents` | admin, analyst, auditor |
| PUT | `/api/v1/copilot/documents/{document_id}/access` | admin |
| POST | `/api/v1/copilot/documents/{document_id}/index` | admin |
| GET | `/api/v1/copilot/documents/{document_id}/source` | admin, analyst, auditor |
| POST | `/api/v1/copilot/questions` | admin, analyst, auditor |
| GET | `/api/v1/copilot/sources/{chunk_id}` | admin, analyst, auditor |
| GET | `/api/v1/data-quality/rules` | admin, analyst, auditor |
| GET | `/api/v1/data-quality/trends` | admin, analyst, auditor |
| POST | `/api/v1/data-quality/uploads` | admin, analyst |
| GET | `/api/v1/data-quality/uploads/{upload_id}/lineage` | admin, analyst, auditor |
| POST | `/api/v1/data-quality/uploads/{upload_id}/validations` | admin, analyst |
| GET | `/api/v1/data-quality/uploads/{upload_id}/validations` | admin, analyst, auditor |
| GET | `/api/v1/data-quality/validations/{run_id}/exceptions` | admin, analyst, auditor |
| GET | `/api/v1/data-quality/validations/{run_id}/rejected-records` | admin, analyst, auditor |
| GET | `/api/v1/data-quality/validations/{run_id}/rows/{row_number}/reviews` | admin, analyst, auditor |
| POST | `/api/v1/data-quality/validations/{run_id}/rows/{row_number}/reviews` | auditor |
| GET | `/api/v1/data-quality/validations/{run_id}/summary` | admin, analyst, auditor |
| GET | `/api/v1/health` | Session or operational endpoint |
| GET | `/api/v1/model-governance/models` | admin, analyst, auditor |
| GET | `/api/v1/model-governance/models/{model_id}/versions` | admin, analyst, auditor |
| POST | `/api/v1/model-governance/versions/{version_id}/actions` | admin, analyst, auditor |
| GET | `/api/v1/model-governance/versions/{version_id}/approvals` | admin, analyst, auditor |
| GET | `/api/v1/model-governance/versions/{version_id}/card` | admin, analyst, auditor |
| PUT | `/api/v1/model-governance/versions/{version_id}/card` | admin, analyst |
| GET | `/api/v1/model-governance/versions/{version_id}/drift` | admin, analyst, auditor |
| POST | `/api/v1/model-governance/versions/{version_id}/drift` | admin, analyst |
| POST | `/api/v1/model-governance/versions/{version_id}/enrollment` | admin, analyst |
| GET | `/api/v1/model-governance/versions/{version_id}/evaluations` | admin, analyst, auditor |
| GET | `/api/v1/model-governance/versions/{version_id}/risks` | admin, analyst, auditor |
| POST | `/api/v1/model-governance/versions/{version_id}/risks` | admin, analyst, auditor |
| POST | `/api/v1/model-governance/versions/{version_id}/risks/{issue_id}/actions` | admin, analyst, auditor |
| GET | `/api/v1/ready` | Session or operational endpoint |
| POST | `/api/v1/reports` | admin, analyst, auditor |
| GET | `/api/v1/reports/audits/{engagement_id}.pdf` | admin, analyst, auditor |
| GET | `/api/v1/reports/datasets` | admin, analyst, auditor, viewer |
| GET | `/api/v1/reports/executive` | admin, analyst, auditor, viewer |
| GET | `/api/v1/reports/exports/{kind}.{format}` | admin, analyst, auditor |
| GET | `/api/v1/reports/indicators` | admin, analyst, auditor |
| GET | `/api/v1/reports/risk-trends/export` | admin, analyst, auditor |
| GET | `/api/v1/reports/{report_id}` | admin, analyst, auditor |
| GET | `/api/v1/reports/{report_id}/download` | admin, analyst, auditor |
| GET | `/api/v1/risk-categories` | admin, analyst, auditor |
| POST | `/api/v1/risk-policies` | admin |
| GET | `/api/v1/risk-policies` | admin, analyst, auditor |
| GET | `/api/v1/risk-policies/template` | admin, analyst, auditor |
| POST | `/api/v1/risks` | admin, analyst |
| GET | `/api/v1/risks` | admin, analyst, auditor |
| GET | `/api/v1/risks/heatmap` | admin, analyst, auditor, viewer |
| POST | `/api/v1/risks/score` | admin, analyst, auditor |
| GET | `/api/v1/risks/trends` | admin, analyst, auditor, viewer |
| PUT | `/api/v1/risks/{risk_id}` | admin, analyst |
| GET | `/api/v1/risks/{risk_id}` | admin, analyst, auditor |
| POST | `/api/v1/risks/{risk_id}/actions` | admin, analyst, auditor |
| POST | `/api/v1/risks/{risk_id}/assessments` | admin, analyst |
| GET | `/api/v1/risks/{risk_id}/assessments` | admin, analyst, auditor |
| GET | `/api/v1/risks/{risk_id}/controls` | admin, analyst, auditor |
| POST | `/api/v1/risks/{risk_id}/controls` | admin, analyst |
| POST | `/api/v1/risks/{risk_id}/evidence` | admin, analyst |
| GET | `/api/v1/risks/{risk_id}/evidence` | admin, analyst, auditor |
| GET | `/api/v1/risks/{risk_id}/history` | admin, analyst, auditor |
| GET | `/api/v1/transactions` | admin, analyst, auditor |
| GET | `/api/v1/transactions/{invoice_id}` | admin, analyst, auditor |
| POST | `/api/v1/users` | admin |
| GET | `/api/v1/users` | admin |
| PUT | `/api/v1/users/{user_id}` | admin |

## ORM relationships

| Table | References |
|---|---|
| anomaly_reviews | anomaly_scoring_runs, invoices, users |
| anomaly_scoring_runs | dataset_generation_runs, departments, model_versions, users |
| application_settings | users |
| approval_records | dataset_generation_runs, employees, expense_claims, invoices, payments, purchase_orders, vendor_bank_account_history, vendors |
| audit_assignments | audit_engagements, users |
| audit_engagements | dataset_generation_runs, departments, users |
| audit_findings | audit_engagements, control_violations, dataset_generation_runs, evidence_records, risk_assessments, users |
| audit_logs | dataset_generation_runs, users |
| audit_workflow_events | audit_engagements, audit_findings, remediation_actions, users |
| auth_sessions | users |
| compliance_documents | departments, users |
| control_definitions | — |
| control_exception_reviews | control_violations, users |
| control_execution_runs | control_definitions, dataset_generation_runs, users |
| control_violations | control_execution_runs, dataset_generation_runs, expense_claims, invoices, payments, purchase_orders, vendors |
| copilot_conversations | users |
| copilot_embeddings | document_chunks |
| copilot_turn_sources | copilot_turns, document_chunks |
| copilot_turns | copilot_conversations |
| dataset_generation_runs | users |
| departments | — |
| document_chunks | compliance_documents |
| document_role_access | compliance_documents, roles |
| drift_reports | dataset_generation_runs, model_versions |
| employee_identity_events | employees |
| employees | dataset_generation_runs, departments, users |
| evidence_attachments | evidence_records |
| evidence_records | audit_engagements, audit_findings, control_violations, dataset_generation_runs, document_chunks, invoices, payments, users |
| expense_claims | dataset_generation_runs, departments, employees, vendors |
| goods_receipt_items | dataset_generation_runs, goods_receipts, purchase_order_items |
| goods_receipts | dataset_generation_runs, employees, purchase_orders |
| ingestion_uploads | dataset_generation_runs, departments, users |
| invoice_items | dataset_generation_runs, invoices, purchase_order_items |
| invoices | dataset_generation_runs, departments, employees, purchase_orders, vendors |
| login_buckets | — |
| management_responses | audit_findings, dataset_generation_runs, remediation_actions, users |
| model_evaluations | dataset_generation_runs, model_versions, users |
| model_governance | departments, model_versions, users |
| model_governance_events | model_governance, users |
| model_issues | model_governance, users |
| model_registry | — |
| model_versions | dataset_generation_runs, model_registry, users |
| payment_allocations | dataset_generation_runs, invoices, payments |
| payments | dataset_generation_runs, employees, vendor_bank_account_history, vendors |
| purchase_order_items | dataset_generation_runs, purchase_orders |
| purchase_orders | dataset_generation_runs, departments, employees, vendors |
| quality_exception_reviews | quality_validation_runs, users |
| quality_validation_runs | ingestion_uploads, users |
| refresh_tokens | auth_sessions |
| remediation_actions | audit_findings, dataset_generation_runs, evidence_records, users |
| report_snapshots | dataset_generation_runs, users |
| risk_assessments | dataset_generation_runs, risk_policies, risk_register, users |
| risk_change_events | risk_assessments, risk_register, users |
| risk_control_mappings | control_definitions, dataset_generation_runs, risk_register |
| risk_evidence_links | anomaly_scoring_runs, control_violations, evidence_records, invoices, risk_register, users |
| risk_policies | users |
| risk_register | dataset_generation_runs, departments, risk_policies, users |
| roles | — |
| staging_records | dataset_generation_runs |
| user_roles | roles, users |
| users | departments |
| vendor_bank_account_history | dataset_generation_runs, employees, vendors |
| vendor_status_events | dataset_generation_runs, employees, vendors |
| vendors | dataset_generation_runs |
