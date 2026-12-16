"""Scoped registry governance, root-lock transactions and immutable evidence history."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from math import log1p
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from app import models
from app.core.enums import ModelStatus
from app.modules.risk.controls.access import Actor
from ml.drift import monitor

from . import domain


def conflicting_enrollment(actor: Actor) -> ColumnElement[bool]:
    """Permit unregistered versions, but fail closed on inconsistent attribution."""
    return (
        select(models.ModelGovernance.id)
        .where(
            models.ModelGovernance.model_version_id == models.ModelVersion.id,
            models.ModelGovernance.department_id.is_distinct_from(actor.department_id),
        )
        .correlate(models.ModelVersion)
        .exists()
    )


def version(session: Session, actor: Actor, vid: UUID, lock: bool = False) -> models.ModelVersion:
    item = session.get(models.ModelVersion, vid, with_for_update=lock, populate_existing=lock)
    if item is None or (
        actor.role != "admin"
        and (
            item.feature_schema.get("department_ids") != [str(actor.department_id)]
            or session.scalar(
                select(conflicting_enrollment(actor))
                .select_from(models.ModelVersion)
                .where(models.ModelVersion.id == vid)
            )
        )
    ):
        raise HTTPException(404, "Model version not found")
    return item


def profile(
    session: Session, actor: Actor, vid: UUID, revision: int | None = None, lock: bool = False
) -> tuple[models.ModelVersion, models.ModelGovernance]:
    item = version(session, actor, vid, revision is not None or lock)
    query = select(models.ModelGovernance).where(models.ModelGovernance.model_version_id == vid)
    row = session.scalar(
        query.with_for_update().execution_options(populate_existing=True)
        if revision is not None or lock
        else query
    )
    if row is None or (actor.role != "admin" and row.department_id != actor.department_id):
        raise HTTPException(404, "Governance enrollment not found")
    if revision is not None and revision != row.revision:
        raise HTTPException(409, "Stale governance revision")
    return item, row


def active_owner(session: Session, uid: UUID, department: UUID) -> None:
    user = session.get(models.User, uid)
    department_row = session.get(models.Department, department)
    role = session.scalar(
        select(models.Role.code)
        .join(models.UserRole, models.Role.id == models.UserRole.role_id)
        .where(models.UserRole.user_id == uid)
    )
    if (
        user is None
        or not user.is_active
        or user.department_id != department
        or role not in {"analyst", "admin"}
        or department_row is None
        or not department_row.is_active
    ):
        raise ValueError("Active same-department model/risk owner required")


def contributors(
    session: Session, item: models.ModelVersion, row: models.ModelGovernance
) -> set[str]:
    authors = session.scalars(
        select(models.ModelGovernanceEvent.actor_id).where(
            models.ModelGovernanceEvent.governance_id == row.id,
            models.ModelGovernanceEvent.action.in_(
                ["enroll", "edit", "submit", "resubmit", "monitor"]
            ),
        )
    )
    return {str(item.submitted_by_id), str(row.owner_id)} | {str(a) for a in authors}


def blockers(session: Session, row: models.ModelGovernance) -> int:
    return len(
        session.scalars(
            select(models.ModelIssue.id).where(
                models.ModelIssue.governance_id == row.id,
                models.ModelIssue.severity.in_(["high", "critical"]),
                models.ModelIssue.status.in_(["open", "mitigating"]),
            )
        ).all()
    )


def approval_digest(item: models.ModelVersion, row: models.ModelGovernance) -> str:
    return domain.digest(
        {
            "model_version_id": str(item.id),
            "training_dataset_id": str(item.training_dataset_id),
            "card": row.card,
            "policy": row.policy,
            "owner": str(row.owner_id),
            "department": str(row.department_id),
            "artifact_checksum": item.artifact_checksum,
            "feature_schema": item.feature_schema,
        }
    )


def event(
    session: Session,
    actor: Actor,
    item: models.ModelVersion,
    row: models.ModelGovernance,
    action: str,
    rationale: str,
    evidence: dict[str, Any] | None = None,
) -> None:
    session.add(
        models.ModelGovernanceEvent(
            id=uuid4(),
            governance_id=row.id,
            actor_id=actor.id,
            revision=row.revision,
            action=action,
            rationale=rationale,
            snapshot={
                "state": row.state,
                "owner_id": str(row.owner_id),
                "card": row.card,
                "policy": row.policy,
                "next_review": str(row.next_review) if row.next_review else None,
                "approved_digest": row.approved_digest,
                "evidence": evidence or {},
            },
        )
    )
    session.add(
        models.AuditLog(
            actor_id=actor.id,
            actor_role=actor.role,
            dataset_id=item.training_dataset_id,
            action=f"model_governance.{action}",
            object_type="model_version",
            object_id=item.id,
            request_id=uuid4(),
            outcome="success",
            safe_metadata={"revision": row.revision, "state": row.state},
        )
    )


def enroll(
    session: Session,
    actor: Actor,
    vid: UUID,
    owner_id: UUID,
    card: dict[str, Any],
    rule: dict[str, Any],
    rationale: str,
) -> models.ModelGovernance:
    if actor.role not in {"admin", "analyst"}:
        raise PermissionError("Model custodian required")
    item = version(session, actor, vid, True)
    if session.scalar(
        select(models.ModelGovernance.id).where(models.ModelGovernance.model_version_id == vid)
    ):
        raise HTTPException(409, "Model already enrolled")
    departments = item.feature_schema.get("department_ids", [])
    if len(departments) != 1:
        raise ValueError("Single-department model required for governance enrollment")
    department = UUID(departments[0])
    active_owner(session, owner_id, department)
    domain.validate_card(card, datetime.now(UTC).date())
    rule = domain.policy(rule)
    if rule != domain.DEFAULT_POLICY and actor.role != "admin":
        raise PermissionError("Only administrators configure approval policy")
    if not rationale.strip():
        raise ValueError("Enrollment rationale required")
    row = models.ModelGovernance(
        id=uuid4(),
        model_version_id=vid,
        owner_id=owner_id,
        department_id=department,
        state="experimental",
        revision=1,
        card=card,
        policy=rule,
        next_review=None,
        approved_digest=None,
    )
    session.add(row)
    item.status, item.approved_by_id, item.approved_at = ModelStatus.REGISTERED, None, None
    session.flush()  # Parent enrollment exists before the immutable event FK is inserted.
    event(session, actor, item, row, "enroll", rationale)
    return row


def edit(
    session: Session,
    actor: Actor,
    vid: UUID,
    revision: int,
    owner_id: UUID,
    card: dict[str, Any],
    rule: dict[str, Any],
    rationale: str,
) -> models.ModelGovernance:
    item, row = profile(session, actor, vid, revision)
    if actor.role not in {"admin", "analyst"} or (
        actor.role != "admin" and actor.id != row.owner_id
    ):
        raise PermissionError("Model owner or administrator required")
    if row.state not in {"experimental", "deprecated"}:
        raise ValueError("Return or deprecate model before changing approved context")
    active_owner(session, owner_id, row.department_id)
    domain.validate_card(card, datetime.now(UTC).date())
    checked = domain.policy(rule)
    if checked != row.policy and actor.role != "admin":
        raise PermissionError("Only administrators configure approval policy")
    if not rationale.strip():
        raise ValueError("Change rationale required")
    row.card, row.policy, row.owner_id = card, checked, owner_id
    row.revision += 1
    row.approved_digest, row.next_review = None, None
    event(session, actor, item, row, "edit", rationale)
    return row


def act(
    session: Session,
    actor: Actor,
    vid: UUID,
    revision: int,
    action: str,
    rationale: str,
    evaluation_id: UUID | None,
    drift_id: UUID | None,
) -> models.ModelGovernance:
    item, row = profile(session, actor, vid, revision)
    today = datetime.now(UTC).date()
    if action in {"submit", "resubmit"} and actor.role != "admin" and actor.id != row.owner_id:
        raise PermissionError("Model owner must submit")
    target = domain.transition(
        row.state, action, actor.role, str(actor.id), contributors(session, item, row), rationale
    )
    evidence: dict[str, Any] = {}
    if action == "approve":
        active_owner(session, row.owner_id, row.department_id)
        domain.validate_card(row.card, today)
        evaluation = session.get(models.ModelEvaluation, evaluation_id) if evaluation_id else None
        drift = session.get(models.DriftReport, drift_id) if drift_id else None
        if (
            evaluation is None
            or drift is None
            or evaluation.model_version_id != vid
            or drift.model_version_id != vid
            or evaluation.dataset_id != item.training_dataset_id
            or drift.baseline_dataset_id != item.training_dataset_id
            or str(evaluation.status) == "fail"
        ):
            raise ValueError("Version-matched measured evaluation and drift evidence required")
        if (
            drift.metrics.get("department_id") != str(row.department_id)
            or drift.metrics.get("source") != "canonical_database"
        ):
            raise ValueError("Canonical same-department monitoring required")
        if evaluation.evaluated_by_id == actor.id:
            raise PermissionError("Evaluation author cannot approve the model")
        explanation = evaluation.metrics.get("model", {}).get("explanation_sample")
        if not explanation or evaluation.metrics.get("model", {}).get("explanation_status"):
            raise ValueError("Recorded explanation evidence required")
        domain.approval_checks(
            evaluation.metrics.get("model", {}).get("test", {}),
            drift.metrics,
            row.policy,
            evaluation.evaluated_at.date(),
            drift.reported_at.date(),
            today,
            blockers(session, row),
        )
        evidence = {
            "evaluation_id": str(evaluation.id),
            "drift_id": str(drift.id),
            "evaluation_checksum": domain.digest(evaluation.metrics),
            "drift_checksum": domain.digest(drift.metrics),
        }
        row.approved_digest = approval_digest(item, row)
        row.next_review = today + timedelta(days=row.policy["review_days"])
        item.status, item.approved_by_id, item.approved_at = (
            ModelStatus.APPROVED,
            actor.id,
            datetime.now(UTC),
        )
    elif target == "under_review" or target == "experimental":
        item.status, item.approved_by_id, item.approved_at = ModelStatus.REGISTERED, None, None
        row.approved_digest, row.next_review = None, None
    else:
        item.status = ModelStatus.RETIRED
    row.state, row.revision = target, row.revision + 1
    event(session, actor, item, row, action, rationale, evidence)
    return row


def inference_guard(session: Session, actor: Actor, item: models.ModelVersion) -> None:
    # Lock order matches mutations: ModelVersion -> ModelGovernance, held through scoring commit.
    locked, row = profile(session, actor, item.id, lock=True)
    domain.authorize_inference(
        row.state, row.next_review, datetime.now(UTC).date(), blockers(session, row)
    )
    if row.approved_digest != approval_digest(locked, row) or locked.status != ModelStatus.APPROVED:
        raise PermissionError("Approved model context changed")
    active_owner(session, row.owner_id, row.department_id)


def open_issue(
    session: Session, actor: Actor, vid: UUID, revision: int, data: dict[str, Any]
) -> models.ModelIssue:
    item, row = profile(session, actor, vid, revision)
    if actor.role not in {"admin", "analyst", "auditor"} or row.state == "retired":
        raise PermissionError("Active model and permitted investigator required")
    active_owner(session, data["owner_id"], row.department_id)
    issue = models.ModelIssue(
        id=uuid4(),
        governance_id=row.id,
        opened_by_id=actor.id,
        closed_by_id=None,
        status="open",
        **data,
    )
    session.add(issue)
    if data["severity"] in {"high", "critical"} and row.state == "approved":
        row.state, row.approved_digest, row.next_review = "under_review", None, None
        item.status, item.approved_by_id, item.approved_at = ModelStatus.REGISTERED, None, None
    row.revision += 1
    event(
        session,
        actor,
        item,
        row,
        "issue_open",
        data["title"],
        {
            "issue_id": str(issue.id),
            "issue": {k: str(v) if isinstance(v, (UUID, date)) else v for k, v in data.items()},
        },
    )
    return issue


def issue_action(
    session: Session,
    actor: Actor,
    vid: UUID,
    revision: int,
    issue_id: UUID,
    action: str,
    evidence: str,
) -> models.ModelIssue:
    item, row = profile(session, actor, vid, revision)
    issue = session.get(models.ModelIssue, issue_id)
    if issue is None or issue.governance_id != row.id:
        raise HTTPException(404, "AI issue not found")
    if action == "mitigate" and actor.role != "admin" and issue.owner_id != actor.id:
        raise PermissionError("Issue owner required")
    issue.status = domain.issue_transition(
        issue.kind,
        issue.status,
        action,
        actor.role,
        str(actor.id),
        {str(issue.owner_id), str(issue.opened_by_id)} | contributors(session, item, row),
        evidence,
    )
    if issue.status in {"resolved", "accepted"}:
        issue.closed_by_id = actor.id
    issue.details = issue.details | {"latest_action": action, "latest_evidence": evidence}
    row.revision += 1
    event(
        session,
        actor,
        item,
        row,
        "issue_" + action,
        evidence,
        {"issue_id": str(issue.id), "status": issue.status, "details": issue.details},
    )
    return issue


def distribution(
    session: Session, dataset_id: UUID, department_id: UUID, start: date, end: date
) -> dict[str, list[float | None]]:
    if start > end or (end - start).days > 366:
        raise ValueError("Monitoring window must span at most 367 days")
    dataset = session.get(models.DatasetGenerationRun, dataset_id)
    if dataset is None or str(dataset.status) != "ready":
        raise ValueError("Ready immutable source dataset required")
    rows = session.execute(
        select(models.Invoice, models.PurchaseOrder)
        .outerjoin(
            models.PurchaseOrder,
            (models.Invoice.purchase_order_id == models.PurchaseOrder.id)
            & (models.Invoice.dataset_id == models.PurchaseOrder.dataset_id),
        )
        .where(
            models.Invoice.dataset_id == dataset_id,
            models.Invoice.department_id == department_id,
            models.Invoice.invoice_date.between(start, end),
            models.Invoice.status == "posted",
            models.Invoice.currency == "USD",
        )
        .order_by(models.Invoice.invoice_date, models.Invoice.id)
        .limit(5001)
    ).all()
    if len(rows) > 5000:
        raise ValueError("Narrow the window; monitoring never silently truncates rows")
    result: dict[str, list[float | None]] = {
        "log_amount": [],
        "po_relative_difference": [],
        "invoice_weekday": [],
    }
    for invoice, order in rows:
        amount = invoice.gross_amount
        result["log_amount"].append(log1p(float(abs(amount))))
        valid_order = (
            order is not None
            and order.department_id == department_id
            and order.currency == "USD"
            and order.ordered_at.date() < invoice.invoice_date
        )
        result["po_relative_difference"].append(
            float((amount - order.total_amount) / max(abs(order.total_amount), Decimal(1)))
            if valid_order
            else None
        )
        result["invoice_weekday"].append(float(invoice.invoice_date.weekday()))
    return result


def drift(
    session: Session,
    actor: Actor,
    vid: UUID,
    revision: int,
    observed_dataset_id: UUID,
    baseline_start: date,
    baseline_end: date,
    observed_start: date,
    observed_end: date,
) -> models.DriftReport:
    item, row = profile(session, actor, vid, revision)
    if actor.role not in {"admin", "analyst"}:
        raise PermissionError("Monitoring operator required")
    if baseline_end >= observed_start or observed_end >= datetime.now(UTC).date():
        raise ValueError("Ordered completed observation windows required")
    reference = distribution(
        session, item.training_dataset_id, row.department_id, baseline_start, baseline_end
    )
    observed = distribution(
        session, observed_dataset_id, row.department_id, observed_start, observed_end
    )
    metrics = monitor(
        reference,
        observed,
        threshold=row.policy["maximum_psi"],
        minimum=row.policy["minimum_monitoring_records"],
    )
    metrics.update(
        source="canonical_database",
        department_id=str(row.department_id),
        scope="posted USD invoice sample; 3 monitoring features, not full model feature matrix",
        baseline_window=[str(baseline_start), str(baseline_end)],
        observed_window=[str(observed_start), str(observed_end)],
    )
    report = models.DriftReport(
        id=uuid4(),
        model_version_id=vid,
        baseline_dataset_id=item.training_dataset_id,
        observed_dataset_id=observed_dataset_id,
        metrics=metrics,
        reported_at=datetime.now(UTC),
        status="not_evaluated"
        if metrics["insufficient_data"]
        else "warning"
        if metrics["drift_detected"]
        else "pass",
    )
    session.add(report)
    if (metrics["drift_detected"] or metrics["insufficient_data"]) and row.state == "approved":
        row.state, row.approved_digest, row.next_review = "under_review", None, None
        item.status, item.approved_by_id, item.approved_at = ModelStatus.REGISTERED, None, None
    row.revision += 1
    event(
        session,
        actor,
        item,
        row,
        "monitor",
        "Feature distribution comparison; no performance inference",
        {"drift_id": str(report.id), "metrics_checksum": domain.digest(metrics)},
    )
    return report
