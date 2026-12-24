# Audit API contract

All paths prefix /api/v1/audits. Twenty method/path definitions are implemented source, not verified business endpoints. Trusted identity integration remains absent, so real protected requests deny by default; X-Role/X-User-ID never authorize. [Workflow](audit/AUDIT_WORKFLOW.md) defines ownership, independent review, lifecycle and attachment limitations.

Every mutation after engagement creation includes the current positive integer engagement `version`, including nested finding/task/response operations and the raw upload query. Stale versions return 409; unauthorized operations are denied, inaccessible nested objects hidden. JSON bodies reject unknown fields. Lists use stable ordering, limit default 50/max 100, offset max 1,000,000; tasks/assignments have enforced 100-row bounds.

| Method | Path | Contract |
| --- | --- | --- |
| POST | /engagements | dataset/department/lead IDs, code/title, scope/objectives, business_processes, period_start/end, rationale |
| GET | /engagements | dataset_id, scoped paginated list |
| GET | /engagements/{id} | Scope/objectives/dates/status/version and assigned auditors |
| POST | /engagements/{id}/actions | activate/complete/cancel/assignment, version/rationale; assignment auditor_id and active |
| POST | /engagements/{id}/findings | Manual report or optional source_violation_id conversion, version/rationale |
| GET | /engagements/{id}/findings | Scoped list with required as_of date and current-state overdue indicators |
| GET | /findings/{id} | Full report, latest genuine management response, as_of date, overdue and engagement version |
| PUT | /findings/{id} | Complete draft-profile edit, version/rationale; assigned auditors only |
| POST | /findings/{id}/actions | submit/approve/return_to_draft/start_remediation/request_validation/return_for_remediation/close, version/rationale; close requires evidence_id |
| POST | /findings/{id}/responses | Control-owner signed response and version |
| GET | /findings/{id}/responses | Immutable response history |
| POST | /findings/{id}/evidence | Raw TXT/CSV body; query version/filename/purpose; no multipart or caller storage path |
| GET | /findings/{id}/evidence | Hash, upload metadata and original control snapshot; viewer denied |
| GET | /findings/{id}/evidence/{evidence_id}/content | Scoped original attachment download, integrity checked, viewer denied |
| POST | /findings/{id}/tasks | description, assigned_to_id, due_date ≤ finding deadline, version |
| GET | /findings/{id}/tasks | Task owners/progress/submission/verification and overdue indicators; required as_of |
| POST | /findings/{id}/tasks/{task_id}/progress | Strict integer progress 0–100, rationale, optional evidence_id, version |
| POST | /findings/{id}/tasks/{task_id}/verification | Independent auditor accepted true/false, rationale, version |
| GET | /findings/{id}/history | Scoped immutable finding/task decision events |
| GET | /engagements/{id}/history | Team/admin-only engagement-wide actions, including assignment history |

Finding profile JSON names: title, condition, criteria, root_cause, business_consequence, financial_exposure, exposure_currency, exposure_basis, risk_rating, recommendation, control_owner_id, deadline. Amount/currency must be explicitly paired, or both explicitly null with a meaningful exposure_basis; unknown is not zero. Rating is low/medium/high/critical. Draft management response is null until the control owner signs a separate response. File downloads are not renderable previews.

For the service flow: create engagement → assign independent auditor → activate → create complete draft from violation/manual judgment → owner response → author submit → independent approve → owner task creation/start → remediation file upload → 100% task progress → request validation → auditor task verification → fresh auditor validation upload → explicit close. Use each returned engagement_version on the next mutation. A rejected task returns the finding to remediation; original progress/evidence/history are retained for explicit resubmission. No API bypasses initial review or treats task submission as verification.
