"""Scoped register transactions; source financial records and alerts are never changed."""

import hashlib
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.core.enums import RiskStatus
from app.modules.risk.controls.access import Actor, allowed_run
from app.modules.risk.erm.domain import (
    Context,
    Policy,
    anomaly_evidence,
    decimal,
    evidence_target,
    score,
    transition,
    writer,
)

PROFILE = (
    "title",
    "description",
    "category",
    "business_process",
    "root_cause",
    "mitigation_strategy",
    "review_date",
    "owner_id",
    "policy_id",
    "appetite_limit",
)


def policy(session: Session, pid: UUID) -> tuple[models.RiskPolicy, Policy]:
    row = session.get(models.RiskPolicy, pid)
    if row is None:
        raise HTTPException(404, "Risk policy not found")
    return row, Policy(**row.configuration)


def get_risk(
    session: Session, actor: Actor, rid: UUID, version: int | None = None
) -> models.RiskRegister:
    risk = (
        session.scalar(
            select(models.RiskRegister).where(models.RiskRegister.id == rid).with_for_update()
        )
        if version is not None
        else session.get(models.RiskRegister, rid)
    )
    if risk is None or (actor.department_id and risk.department_id != actor.department_id):
        raise HTTPException(404, "Risk not found")
    if version is not None and risk.lock_version != version:
        raise HTTPException(409, "Risk changed; reload current version")
    return risk


def state(risk: models.RiskRegister) -> dict[str, Any]:
    fields = (
        "id",
        "dataset_id",
        "code",
        "department_id",
        "created_by_id",
        "status",
        "lock_version",
        "assessment_stale",
        "escalated",
    ) + PROFILE
    return {
        key: value.isoformat()
        if isinstance(value := getattr(risk, key), (date, datetime))
        else str(value)
        if isinstance(value, (UUID, Decimal))
        else value
        for key in fields
    }


def assessment(session: Session, risk: models.RiskRegister) -> models.RiskAssessment | None:
    return session.scalar(
        select(models.RiskAssessment)
        .where(
            models.RiskAssessment.risk_id == risk.id,
            models.RiskAssessment.dataset_id == risk.dataset_id,
        )
        .order_by(
            models.RiskAssessment.register_version.desc().nulls_last(),
            models.RiskAssessment.assessed_at.desc(),
            models.RiskAssessment.id.desc(),
        )
        .limit(1)
    )


def evidence_ids(session: Session, risk: models.RiskRegister) -> list[UUID]:
    ids = list(
        session.scalars(
            select(models.RiskEvidenceLink.id)
            .where(
                models.RiskEvidenceLink.dataset_id == risk.dataset_id,
                models.RiskEvidenceLink.risk_id == risk.id,
            )
            .order_by(models.RiskEvidenceLink.id)
            .limit(1001)
        )
    )
    if len(ids) > 1000:
        raise HTTPException(422, "Risk evidence bound exceeded")
    return ids


def context(
    session: Session, actor: Actor, risk: models.RiskRegister
) -> tuple[Context, models.RiskAssessment | None]:
    latest = assessment(session, risk)
    reviewed = False
    if latest is not None:
        reviewed = (
            session.scalar(
                select(models.RiskChangeEvent.id)
                .where(
                    models.RiskChangeEvent.risk_id == risk.id,
                    models.RiskChangeEvent.assessment_id == latest.id,
                    models.RiskChangeEvent.action == "review",
                )
                .limit(1)
            )
            is not None
        )
    return Context(
        status=str(risk.status),
        actor_id=str(actor.id),
        role=actor.role,
        owner_id=str(risk.owner_id),
        creator_id=str(risk.created_by_id) if risk.created_by_id else None,
        assessor_id=str(latest.assessed_by_id) if latest else None,
        assessed=bool(latest and latest.details),
        stale=risk.assessment_stale,
        reviewed=reviewed,
        within_appetite=bool(
            latest and latest.details and latest.details["score"]["within_appetite"]
        ),
        evidence_count=len(evidence_ids(session, risk)),
        mitigation=risk.mitigation_strategy or "",
        review_date=risk.review_date,
    ), latest


def event(
    session: Session,
    actor: Actor,
    risk: models.RiskRegister,
    action: str,
    before: dict[str, Any],
    rationale: str,
    aid: UUID | None = None,
    request_id: UUID | None = None,
) -> None:
    session.flush()
    session.add(
        models.RiskChangeEvent(
            id=uuid4(),
            dataset_id=risk.dataset_id,
            risk_id=risk.id,
            actor_id=actor.id,
            assessment_id=aid,
            version=risk.lock_version,
            action=action,
            rationale=rationale,
            before_state=before,
            after_state=state(risk),
            created_at=datetime.now(UTC),
        )
    )
    session.add(
        models.AuditLog(
            actor_id=actor.id,
            actor_role=actor.role,
            dataset_id=risk.dataset_id,
            action=f"risk.{action}",
            object_type="risk",
            object_id=risk.id,
            request_id=request_id or uuid4(),
            outcome="success",
            safe_metadata={"version": risk.lock_version},
        )
    )
    session.commit()


def profile(session: Session, data: dict[str, Any], department: UUID) -> None:
    owner = session.get(models.User, data["owner_id"])
    if not owner or not owner.is_active or owner.department_id != department:
        raise ValueError("Risk owner must be an active user in the risk department")
    _, config = policy(session, data["policy_id"])
    if data["category"] not in config.categories:
        raise ValueError("Unknown category for selected policy")
    if data.get("appetite_limit") is not None:
        data["appetite_limit"] = decimal(data["appetite_limit"])
    for key in ("title", "description", "root_cause", "business_process"):
        if not data[key].strip():
            raise ValueError("Business context must not be blank")


def create(
    session: Session, actor: Actor, data: dict[str, Any], rationale: str, request_id: UUID
) -> models.RiskRegister:
    writer(actor.role, str(actor.id))
    if actor.department_id and data["department_id"] != actor.department_id:
        raise PermissionError("Department scope required")
    if actor.role == "analyst" and data["owner_id"] != actor.id:
        raise PermissionError("Analyst creates risks assigned to self")
    department = session.get(models.Department, data["department_id"])
    dataset = session.get(models.DatasetGenerationRun, data["dataset_id"])
    if not department or not department.is_active or not dataset or dataset.status != "ready":
        raise ValueError("Active department and ready dataset required")
    profile(session, data, data["department_id"])
    risk = models.RiskRegister(
        id=uuid4(),
        **data,
        status=RiskStatus.OPEN,
        created_by_id=actor.id,
        lock_version=1,
        assessment_stale=True,
        escalated=False,
    )
    session.add(risk)
    event(session, actor, risk, "create", {}, rationale, request_id=request_id)
    return risk


def edit(
    session: Session,
    actor: Actor,
    risk: models.RiskRegister,
    data: dict[str, Any],
    rationale: str,
    request_id: UUID,
) -> None:
    ctx, _ = context(session, actor, risk)
    transition(ctx, "edit", datetime.now(UTC).date())
    profile(session, data, risk.department_id)
    before = state(risk)
    for key in PROFILE:
        setattr(risk, key, data[key])
    if risk.created_by_id is None:
        risk.created_by_id = (
            actor.id
        )  # Explicit adoption of legacy context, never a fabricated backfill.
    risk.status, risk.assessment_stale = RiskStatus.OPEN, True
    risk.lock_version += 1
    event(session, actor, risk, "edit", before, rationale, request_id=request_id)


def assess(
    session: Session,
    actor: Actor,
    risk: models.RiskRegister,
    data: dict[str, Any],
    rationale: str,
    request_id: UUID,
) -> models.RiskAssessment:
    ctx, _ = context(session, actor, risk)
    transition(ctx, "assess", datetime.now(UTC).date())
    if (
        risk.policy_id is None
        or not risk.category
        or not risk.root_cause
        or not risk.business_process
        or risk.created_by_id is None
    ):
        raise ValueError("Complete/adopt register context before assessment")
    _, config = policy(session, risk.policy_id)
    result = score(
        config,
        category=risk.category,
        appetite=str(risk.appetite_limit) if risk.appetite_limit is not None else None,
        **data,
    )
    evidence = evidence_ids(session, risk)
    controls = list(
        session.scalars(
            select(models.RiskControlMapping.control_definition_id)
            .where(
                models.RiskControlMapping.risk_id == risk.id,
                models.RiskControlMapping.dataset_id == risk.dataset_id,
            )
            .order_by(models.RiskControlMapping.control_definition_id)
            .limit(101)
        )
    )
    if (
        not evidence
        or (decimal(data["effectiveness"], "1") > 0 and not controls)
        or len(controls) > 100
    ):
        raise ValueError(
            "Supporting evidence and mapped controls for nonzero effectiveness required"
        )
    before = state(risk)
    risk.lock_version += 1
    row = models.RiskAssessment(
        id=uuid4(),
        dataset_id=risk.dataset_id,
        risk_id=risk.id,
        assessed_by_id=actor.id,
        assessed_at=datetime.now(UTC),
        likelihood=result["likelihood"],
        impact=result["impact"],
        residual_likelihood=None,
        residual_impact=None,
        exposure_amount=decimal(result["exposure_amount"], "9999999999999999.9999")
        if result["exposure_amount"] is not None
        else None,
        currency=result["currency"],
        rationale=rationale,
        policy_id=risk.policy_id,
        register_version=risk.lock_version,
        financial_impact=result["financial_impact"],
        operational_impact=result["operational_impact"],
        effectiveness=decimal(result["effectiveness"], "1"),
        inherent_score=int(decimal(result["inherent"])),
        residual_score=decimal(result["residual"]),
        details={
            "score": result,
            "context": before,
            "controls": [str(c) for c in controls],
            "evidence_ids": [str(e) for e in evidence],
        },
    )
    session.add(row)
    risk.status, risk.assessment_stale = RiskStatus.OPEN, False
    event(session, actor, risk, "assess", before, rationale, row.id, request_id)
    return row


def act(
    session: Session,
    actor: Actor,
    risk: models.RiskRegister,
    action: str,
    rationale: str,
    request_id: UUID,
) -> None:
    ctx, latest = context(session, actor, risk)
    status, escalation = transition(ctx, action, datetime.now(UTC).date())
    before = state(risk)
    risk.status = RiskStatus(status)
    if escalation is not None:
        risk.escalated = escalation
    if action == "reopen":
        risk.assessment_stale = True
    risk.lock_version += 1
    event(
        session, actor, risk, action, before, rationale, latest.id if latest else None, request_id
    )


def link_control(
    session: Session,
    actor: Actor,
    risk: models.RiskRegister,
    cid: UUID,
    rationale: str,
    request_id: UUID,
) -> UUID:
    ctx, _ = context(session, actor, risk)
    transition(ctx, "link_control", datetime.now(UTC).date())
    if session.get(models.ControlDefinition, cid) is None:
        raise ValueError("Control definition not found")
    existing = session.scalar(
        select(models.RiskControlMapping).where(
            models.RiskControlMapping.dataset_id == risk.dataset_id,
            models.RiskControlMapping.risk_id == risk.id,
            models.RiskControlMapping.control_definition_id == cid,
        )
    )
    if existing:
        return existing.id
    count = (
        session.scalar(
            select(func.count())
            .select_from(models.RiskControlMapping)
            .where(models.RiskControlMapping.risk_id == risk.id)
        )
        or 0
    )
    if count >= 100:
        raise ValueError("At most 100 mapped control versions per risk")
    row = models.RiskControlMapping(
        id=uuid4(),
        dataset_id=risk.dataset_id,
        risk_id=risk.id,
        control_definition_id=cid,
        rationale=rationale,
    )
    before = state(risk)
    session.add(row)
    risk.lock_version += 1
    risk.status, risk.assessment_stale = RiskStatus.OPEN, True
    event(session, actor, risk, "link_control", before, rationale, request_id=request_id)
    return row.id


def link_evidence(
    session: Session,
    actor: Actor,
    risk: models.RiskRegister,
    data: dict[str, Any],
    request_id: UUID,
) -> UUID:
    ctx, _ = context(session, actor, risk)
    transition(ctx, "link_evidence", datetime.now(UTC).date())
    if len(evidence_ids(session, risk)) >= 1000:
        raise ValueError("At most 1000 evidence links per risk")
    kind = data["kind"]
    evidence_target(
        kind,
        {
            key
            for key in ("violation_id", "evidence_id", "anomaly_run_id", "invoice_id")
            if data.get(key) is not None
        },
    )
    snapshot: dict[str, Any] = {"description": data["description"], "kind": kind}
    if kind == "control":
        violation = session.get(models.ControlViolation, data["violation_id"])
        if not violation or violation.dataset_id != risk.dataset_id:
            raise PermissionError("Control violation not accessible")
        control_run = session.get(models.ControlExecutionRun, violation.run_id)
        if control_run is None:
            raise PermissionError("Control run not accessible")
        allowed_run(actor, control_run)
        if control_run.parameters["scope"].get("department_id") != str(risk.department_id):
            raise PermissionError("Risk links require department-scoped evidence")
        snapshot.update(
            violation_id=str(violation.id), run_id=str(control_run.id), evidence=violation.evidence
        )
    elif kind == "anomaly":
        anomaly_run = session.get(models.AnomalyScoringRun, data["anomaly_run_id"])
        if anomaly_run is None:
            raise PermissionError("Department anomaly run not accessible")
        captured = anomaly_evidence(
            {
                "id": str(anomaly_run.id),
                "dataset_id": str(anomaly_run.dataset_id),
                "department_id": str(anomaly_run.department_id),
                "status": anomaly_run.status,
                "result": anomaly_run.result,
                "model_version_id": str(anomaly_run.model_version_id),
            },
            str(risk.dataset_id),
            str(risk.department_id),
            str(data["invoice_id"]),
        )
        invoice = session.get(models.Invoice, data["invoice_id"])
        if (
            not invoice
            or invoice.dataset_id != risk.dataset_id
            or invoice.department_id != risk.department_id
        ):
            raise PermissionError("Invoice scope mismatch")
        snapshot.update(captured)
    elif kind == "audit":
        record = session.get(models.EvidenceRecord, data["evidence_id"])
        if record and record.finding_id and record.kind is not None:
            from app.modules.findings.workflow.service import finding as authorized_finding

            authorized_finding(session, actor, record.finding_id)
        collector = session.get(models.User, record.collected_by_id) if record else None
        if (
            not record
            or record.dataset_id != risk.dataset_id
            or record.invoice_id is None
            or not collector
            or collector.department_id != risk.department_id
        ):
            raise PermissionError("Audit evidence not accessible")
        if record.control_violation_id or record.document_chunk_id:
            raise ValueError(
                "Use a directly scoped control link; document ACL integration is not available"
            )
        if record.payment_id is not None:
            raise ValueError(
                "Payment evidence needs allocation scope; link an invoice/control instead"
            )
        invoice = session.get(models.Invoice, record.invoice_id)
        if (
            not invoice
            or invoice.dataset_id != risk.dataset_id
            or invoice.department_id != risk.department_id
        ):
            raise PermissionError("Evidence invoice outside scope")
        snapshot.update(evidence_id=str(record.id), checksum=record.checksum, title=record.title)
    elif kind != "note":
        raise ValueError("Unsupported evidence kind")
    before = state(risk)
    row = models.RiskEvidenceLink(
        id=uuid4(),
        dataset_id=risk.dataset_id,
        risk_id=risk.id,
        linked_by_id=actor.id,
        **data,
        snapshot=snapshot,
        checksum=hashlib.sha256(
            json.dumps(snapshot, sort_keys=True, default=str).encode()
        ).hexdigest(),
    )
    session.add(row)
    risk.lock_version += 1
    risk.status, risk.assessment_stale = RiskStatus.OPEN, True
    event(session, actor, risk, "link_evidence", before, data["description"], request_id=request_id)
    return row.id
