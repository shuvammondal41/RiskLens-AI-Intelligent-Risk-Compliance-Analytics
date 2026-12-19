"""Explicit route allowlist; domain services additionally enforce object scope and independence.
Adding a route requires a deliberate permission decision and inventory test update.
"""

from uuid import UUID

ROLE_NAMES = {
    "admin": "Administrator",
    "analyst": "Risk Analyst",
    "auditor": "Internal Auditor",
    "viewer": "Executive Viewer",
}
ROUTE_ROLES = {
    ("GET", "/api/v1/reports/indicators"): ("admin", "analyst", "auditor"),
    ("POST", "/api/v1/reports"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/reports/{report_id}"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/reports/{report_id}/download"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/reports/exports/{kind}.{format}"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/reports/audits/{engagement_id}.pdf"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/reports/executive"): ("admin", "analyst", "auditor", "viewer"),
    ("GET", "/api/v1/reports/datasets"): ("admin", "analyst", "auditor", "viewer"),
    ("GET", "/api/v1/reports/risk-trends/export"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/transactions"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/transactions/{invoice_id}"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/anomalies/runs"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/audits/remediation"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/audit-logs"): ("admin",),
    ("POST", "/api/v1/copilot/documents"): ("admin",),
    ("GET", "/api/v1/copilot/documents"): ("admin", "analyst", "auditor"),
    ("POST", "/api/v1/copilot/documents/{document_id}/index"): ("admin",),
    ("PUT", "/api/v1/copilot/documents/{document_id}/access"): ("admin",),
    ("GET", "/api/v1/copilot/documents/{document_id}/source"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/copilot/sources/{chunk_id}"): ("admin", "analyst", "auditor"),
    ("POST", "/api/v1/copilot/questions"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/copilot/conversations"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/copilot/conversations/{conversation_id}"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/auth/me"): ("admin", "analyst", "auditor", "viewer"),
    ("GET", "/api/v1/users"): ("admin",),
    ("POST", "/api/v1/users"): ("admin",),
    ("PUT", "/api/v1/users/{user_id}"): ("admin",),
    ("GET", "/api/v1/anomalies/models/{version_id}/evaluation"): ("admin", "auditor"),
    ("GET", "/api/v1/anomalies/runs/{run_id}"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/anomalies/runs/{run_id}/explanations"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/anomalies/runs/{run_id}/invoices/{invoice_id}/reviews"): (
        "admin",
        "analyst",
        "auditor",
    ),
    ("GET", "/api/v1/audits/engagements"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/audits/engagements/{engagement_id}"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/audits/engagements/{engagement_id}/findings"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/audits/engagements/{engagement_id}/history"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/audits/findings/{finding_id}"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/audits/findings/{finding_id}/evidence"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/audits/findings/{finding_id}/evidence/{evidence_id}/content"): (
        "admin",
        "analyst",
        "auditor",
    ),
    ("GET", "/api/v1/audits/findings/{finding_id}/history"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/audits/findings/{finding_id}/responses"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/audits/findings/{finding_id}/tasks"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/control-exceptions/{exception_id}/evidence"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/control-exceptions/{exception_id}/reviews"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/control-runs"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/control-runs/exposure"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/control-runs/{run_id}"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/control-runs/{run_id}/coverage"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/control-runs/{run_id}/results"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/controls"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/data-quality/rules"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/data-quality/trends"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/data-quality/uploads/{upload_id}/lineage"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/data-quality/uploads/{upload_id}/validations"): (
        "admin",
        "analyst",
        "auditor",
    ),
    ("GET", "/api/v1/data-quality/validations/{run_id}/exceptions"): (
        "admin",
        "analyst",
        "auditor",
    ),
    ("GET", "/api/v1/data-quality/validations/{run_id}/rejected-records"): (
        "admin",
        "analyst",
        "auditor",
    ),
    ("GET", "/api/v1/data-quality/validations/{run_id}/rows/{row_number}/reviews"): (
        "admin",
        "analyst",
        "auditor",
    ),
    ("GET", "/api/v1/data-quality/validations/{run_id}/summary"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/risk-categories"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/risk-policies"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/risk-policies/template"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/risks"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/risks/heatmap"): ("admin", "analyst", "auditor", "viewer"),
    ("GET", "/api/v1/risks/trends"): ("admin", "analyst", "auditor", "viewer"),
    ("GET", "/api/v1/risks/{risk_id}"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/risks/{risk_id}/assessments"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/risks/{risk_id}/controls"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/risks/{risk_id}/evidence"): ("admin", "analyst", "auditor"),
    ("GET", "/api/v1/risks/{risk_id}/history"): ("admin", "analyst", "auditor"),
    ("POST", "/api/v1/anomalies/batch"): ("admin", "analyst"),
    ("POST", "/api/v1/anomalies/runs/{run_id}/invoices/{invoice_id}/reviews"): ("auditor",),
    ("POST", "/api/v1/anomalies/score"): ("admin", "analyst"),
    ("POST", "/api/v1/audits/engagements"): ("admin", "auditor"),
    ("POST", "/api/v1/audits/engagements/{engagement_id}/actions"): ("admin", "auditor"),
    ("POST", "/api/v1/audits/engagements/{engagement_id}/findings"): ("auditor",),
    ("POST", "/api/v1/audits/findings/{finding_id}/actions"): ("analyst", "auditor"),
    ("POST", "/api/v1/audits/findings/{finding_id}/evidence"): ("analyst", "auditor"),
    ("POST", "/api/v1/audits/findings/{finding_id}/responses"): ("analyst",),
    ("POST", "/api/v1/audits/findings/{finding_id}/tasks"): ("analyst",),
    ("POST", "/api/v1/audits/findings/{finding_id}/tasks/{task_id}/progress"): ("analyst",),
    ("POST", "/api/v1/audits/findings/{finding_id}/tasks/{task_id}/verification"): ("auditor",),
    ("POST", "/api/v1/control-exceptions/{exception_id}/reviews"): ("auditor",),
    ("POST", "/api/v1/control-runs"): ("admin", "analyst"),
    ("POST", "/api/v1/control-runs/{run_id}/retry"): ("admin", "analyst"),
    ("POST", "/api/v1/data-quality/uploads"): ("admin", "analyst"),
    ("POST", "/api/v1/data-quality/uploads/{upload_id}/validations"): ("admin", "analyst"),
    ("POST", "/api/v1/data-quality/validations/{run_id}/rows/{row_number}/reviews"): ("auditor",),
    ("POST", "/api/v1/risk-policies"): ("admin",),
    ("POST", "/api/v1/risks"): ("admin", "analyst"),
    ("POST", "/api/v1/risks/score"): ("admin", "analyst", "auditor"),
    ("POST", "/api/v1/risks/{risk_id}/actions"): ("admin", "analyst", "auditor"),
    ("POST", "/api/v1/risks/{risk_id}/assessments"): ("admin", "analyst"),
    ("POST", "/api/v1/risks/{risk_id}/controls"): ("admin", "analyst"),
    ("POST", "/api/v1/risks/{risk_id}/evidence"): ("admin", "analyst"),
    ("PUT", "/api/v1/audits/findings/{finding_id}"): ("auditor",),
    ("PUT", "/api/v1/risks/{risk_id}"): ("admin", "analyst"),
}


# Model governance remains department-scoped; viewers have no policy/model source access.
for _method, _suffix, _roles in (
    ("GET", "/models", ("admin", "analyst", "auditor")),
    ("GET", "/models/{model_id}/versions", ("admin", "analyst", "auditor")),
    ("GET", "/versions/{version_id}/card", ("admin", "analyst", "auditor")),
    ("POST", "/versions/{version_id}/enrollment", ("admin", "analyst")),
    ("PUT", "/versions/{version_id}/card", ("admin", "analyst")),
    ("POST", "/versions/{version_id}/actions", ("admin", "analyst", "auditor")),
    ("GET", "/versions/{version_id}/evaluations", ("admin", "analyst", "auditor")),
    ("GET", "/versions/{version_id}/drift", ("admin", "analyst", "auditor")),
    ("POST", "/versions/{version_id}/drift", ("admin", "analyst")),
    ("GET", "/versions/{version_id}/approvals", ("admin", "analyst", "auditor")),
    ("GET", "/versions/{version_id}/risks", ("admin", "analyst", "auditor")),
    ("POST", "/versions/{version_id}/risks", ("admin", "analyst", "auditor")),
    ("POST", "/versions/{version_id}/risks/{issue_id}/actions", ("admin", "analyst", "auditor")),
):
    ROUTE_ROLES[_method, "/api/v1/model-governance" + _suffix] = _roles


def permissions_for(role: str) -> list[str]:
    """Presentation hints derived from the same allowlist used by principal."""
    return sorted(
        f"{method} {path}" for (method, path), roles in ROUTE_ROLES.items() if role in roles
    )


def authorize_route(role: str, method: str, path: str) -> None:
    if role not in ROUTE_ROLES.get((method, path), ()):
        raise PermissionError("Route permission denied")


def same_department(
    actor_department: str | UUID | None, object_department: str | UUID | None
) -> None:
    if actor_department is not None and actor_department != object_department:
        raise PermissionError("Object outside department scope")


def mask_email(email: str) -> str:
    _, _, domain = email.partition("@")
    return "***@" + domain


def retain_administrator(
    current_role: str, active: bool, new_role: str, new_active: bool, another_active_admin: bool
) -> None:
    if (
        current_role == "admin"
        and active
        and (new_role != "admin" or not new_active)
        and not another_active_admin
    ):
        raise ValueError("Retain an active administrator")
