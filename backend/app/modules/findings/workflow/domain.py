from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

STATES = ("draft", "under_review", "approved", "remediation_in_progress", "validation", "closed")


def money(value: str | None, currency: str | None) -> Decimal | None:
    import re

    if (value is None) != (currency is None):
        raise ValueError("Estimate and currency must be supplied together")
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,4})?", value):
        raise ValueError("Use a nonnegative decimal string, maximum NUMERIC(20,4)")
    if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Three uppercase currency letters required")
    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("Invalid financial estimate") from exc


@dataclass(frozen=True)
class Context:
    status: str
    actor_id: str
    role: str
    creator_id: str
    owner_id: str
    assigned_auditor: bool = False
    complete_profile: bool = True
    evidence_count: int = 0
    responses: int = 0
    tasks: int = 0
    submitted_tasks: int = 0
    verified_tasks: int = 0
    closure_evidence: bool = False
    contributors: frozenset[str] = field(default_factory=frozenset)


def auditor(context: Context, independent: bool = False) -> None:
    if context.role != "auditor" or not context.assigned_auditor:
        raise PermissionError("Currently assigned auditor required")
    if independent and context.actor_id in context.contributors | {
        context.creator_id,
        context.owner_id,
    }:
        raise PermissionError("Reviewer must be independent of author and remediation contributors")


def manager(context: Context) -> None:
    if context.role != "analyst" or context.actor_id != context.owner_id:
        raise PermissionError("Current control owner required")


def transition(context: Context, action: str) -> str:
    if context.status not in STATES:
        raise ValueError("Legacy finding is read-only; no automatic status migration")
    if action == "submit":
        auditor(context)
        if (
            context.status != "draft"
            or not context.complete_profile
            or not context.evidence_count
            or not context.responses
        ):
            raise ValueError("Complete draft, evidence and signed management response required")
        return "under_review"
    if action in {"approve", "return_to_draft"}:
        auditor(context, independent=True)
        if context.status != "under_review":
            raise ValueError("Finding must be under review")
        return "approved" if action == "approve" else "draft"
    if action == "start_remediation":
        manager(context)
        if context.status != "approved":
            raise ValueError("Only an approved finding starts remediation")
        return "remediation_in_progress"
    if action == "request_validation":
        manager(context)
        if (
            context.status != "remediation_in_progress"
            or not context.tasks
            or context.submitted_tasks != context.tasks
        ):
            raise ValueError("Every task must be submitted with completion evidence")
        return "validation"
    if action == "return_for_remediation":
        auditor(context, independent=True)
        if context.status != "validation":
            raise ValueError("Finding must be in validation")
        return "remediation_in_progress"
    if action == "close":
        auditor(context, independent=True)
        if (
            context.status != "validation"
            or not context.tasks
            or context.verified_tasks != context.tasks
            or not context.closure_evidence
        ):
            raise ValueError("Independently verified tasks and closure evidence required")
        return "closed"
    raise ValueError("Unsupported finding action")


def progress(
    role: str,
    actor_id: str,
    assignee_id: str,
    owner_id: str,
    finding_status: str,
    task_status: str,
    percent: int,
    has_evidence: bool,
) -> None:
    if role != "analyst" or actor_id not in {assignee_id, owner_id}:
        raise PermissionError("Task assignee or control owner required")
    if finding_status != "remediation_in_progress" or task_status == "completed":
        raise ValueError("Only unverified tasks in active remediation can change")
    if type(percent) is not int or not 0 <= percent <= 100:
        raise ValueError("Progress must be an integer from 0 to 100")
    if percent == 100 and not has_evidence:
        raise ValueError("Original remediation attachment required at 100 percent")


def overdue(due_date: date, as_of: date, complete: bool) -> bool:
    return not complete and due_date < as_of


def verify_task(
    context: Context, task_owner_id: str, percent: int | None, submitted: bool, has_evidence: bool
) -> None:
    auditor(context, independent=True)
    if context.actor_id == task_owner_id:
        raise PermissionError("Task owner cannot verify own completion after a role change")
    if context.status != "validation" or percent != 100 or not submitted or not has_evidence:
        raise ValueError("Submitted task at 100 percent with original evidence required")


def validation_fresh(captured_version: int | None, latest_verification_version: int | None) -> bool:
    return (
        type(captured_version) is int
        and type(latest_verification_version) is int
        and 0 < latest_verification_version <= captured_version
    )
