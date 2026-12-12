"""Pure authorization guards shared by the SQL inference service and tests."""

from typing import Any


def authorize_scope(role: Any, department_id: Any, manifest: Any) -> Any:
    if role not in {"admin", "analyst", "auditor", "viewer"}:
        raise PermissionError("Known role required")
    if role != "admin" and (
        department_id is None or manifest["department_ids"] != [str(department_id)]
    ):
        raise PermissionError("Model context outside department scope")


def authorize_writer(role: Any) -> Any:
    if role not in {"admin", "analyst"}:
        raise PermissionError("Analyst or admin required")


def authorize_reviewer(role: Any, actor_id: Any, requester_id: Any) -> Any:
    if role != "auditor" or actor_id == requester_id:
        raise PermissionError("Independent auditor required")


def authorize_prediction_dates(invoices: Any, validation_end: Any) -> Any:
    from datetime import date

    boundary = date.fromisoformat(validation_end)
    if any(date.fromisoformat(str(r["invoice_date"])[:10]) <= boundary for r in invoices):
        raise ValueError(
            "Scoring must follow threshold-validation cutoff; LOF never scores fitted rows"
        )
