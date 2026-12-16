"""Serialized engagement mutations with atomic application history/audit publication."""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app import models
from app.core.enums import ActionStatus, AuditStatus, FindingStatus, Severity
from app.modules.findings.workflow import domain, files
from app.modules.risk.controls.access import Actor, resolve_actor


def visible_engagements(actor: Actor) -> Select[tuple[models.AuditEngagement]]:
    """Shared read scope for engagement, remediation and dataset discovery queries."""
    query = select(models.AuditEngagement)
    if actor.department_id:
        query = query.where(models.AuditEngagement.department_id == actor.department_id)
    if actor.role == "auditor":
        query = query.where(
            models.AuditEngagement.id.in_(
                select(models.AuditAssignment.engagement_id).where(
                    models.AuditAssignment.auditor_id == actor.id,
                    models.AuditAssignment.active.is_(True),
                )
            )
        )
    return query


def visible_findings(actor: Actor) -> Select[tuple[models.AuditFinding]]:
    finding = models.AuditFinding
    query = select(finding).where(
        finding.engagement_id.in_(
            visible_engagements(actor).with_only_columns(models.AuditEngagement.id)
        )
    )
    if actor.role == "analyst":
        query = query.where(
            (finding.owner_id == actor.id)
            | finding.id.in_(
                select(models.RemediationAction.finding_id).where(
                    models.RemediationAction.assigned_to_id == actor.id
                )
            )
        )
    return query


def visible_tasks(actor: Actor) -> Select[tuple[models.RemediationAction]]:
    task = models.RemediationAction
    finding = models.AuditFinding
    query = (
        select(task)
        .join(task.finding)
        .where(
            finding.engagement_id.in_(
                visible_engagements(actor).with_only_columns(models.AuditEngagement.id)
            )
        )
    )
    if actor.role == "analyst":
        query = query.where((task.assigned_to_id == actor.id) | (finding.owner_id == actor.id))
    return query


def assigned(session: Session, actor: Actor, engagement: models.AuditEngagement) -> bool:
    return (
        actor.role == "auditor"
        and session.scalar(
            select(models.AuditAssignment.id)
            .where(
                models.AuditAssignment.engagement_id == engagement.id,
                models.AuditAssignment.auditor_id == actor.id,
                models.AuditAssignment.active.is_(True),
            )
            .limit(1)
        )
        is not None
    )


def engagement(
    session: Session, actor: Actor, eid: UUID, version: int | None = None
) -> models.AuditEngagement:
    row = (
        session.scalar(
            select(models.AuditEngagement).where(models.AuditEngagement.id == eid).with_for_update()
        )
        if version is not None
        else session.get(models.AuditEngagement, eid)
    )
    if (
        not row
        or (actor.department_id and row.department_id != actor.department_id)
        or (actor.role == "auditor" and not assigned(session, actor, row))
    ):
        raise HTTPException(404, "Engagement not found")
    if version is not None and (row.workflow_version != 1 or row.lock_version != version):
        raise HTTPException(409, "Legacy engagement or stale engagement version")
    return row


def finding(
    session: Session, actor: Actor, fid: UUID, version: int | None = None
) -> tuple[models.AuditEngagement, models.AuditFinding]:
    row = session.get(models.AuditFinding, fid)
    if row is None:
        raise HTTPException(404, "Finding not found")
    eng = engagement(session, actor, row.engagement_id, version)
    if actor.role == "analyst" and row.owner_id != actor.id:
        task = session.scalar(
            select(models.RemediationAction.id)
            .where(
                models.RemediationAction.finding_id == fid,
                models.RemediationAction.assigned_to_id == actor.id,
            )
            .limit(1)
        )
        if task is None:
            raise HTTPException(404, "Finding not found")
    if actor.role == "viewer" and str(row.status) in {"draft", "under_review", "open", "in_review"}:
        raise HTTPException(404, "Finding not found")
    if version is not None and row.workflow_version != 1:
        raise HTTPException(409, "Legacy finding is read-only")
    return eng, row


def member(session: Session, uid: UUID, department: UUID | None, role: str) -> None:
    if department is None:
        raise ValueError("Active same-department user with required role needed")
    actor = resolve_actor(session, uid)
    if actor.role != role or actor.department_id != department:
        raise ValueError("Active same-department user with required role needed")


def event(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    action: str,
    reason: str,
    changes: dict[str, Any],
    request_id: UUID,
    item: models.AuditFinding | None = None,
    task: models.RemediationAction | None = None,
) -> None:
    if action != "engagement_create":
        eng.lock_version += 1
    if item and action != "finding_create":
        item.lock_version += 1
    session.flush()
    session.add(
        models.AuditWorkflowEvent(
            dataset_id=eng.dataset_id,
            engagement_id=eng.id,
            finding_id=item.id if item else None,
            task_id=task.id if task else None,
            actor_id=actor.id,
            version=eng.lock_version,
            action=action,
            rationale=reason,
            changes=changes,
            created_at=datetime.now(UTC),
        )
    )
    session.add(
        models.AuditLog(
            actor_id=actor.id,
            actor_role=actor.role,
            dataset_id=eng.dataset_id,
            action=f"audit.{action}",
            object_type="audit_engagement",
            object_id=eng.id,
            request_id=request_id,
            outcome="success",
            safe_metadata={"version": eng.lock_version},
        )
    )
    session.commit()


def context(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    item: models.AuditFinding,
    closure_evidence: bool = False,
) -> domain.Context:
    tasks = session.scalars(
        select(models.RemediationAction)
        .where(models.RemediationAction.finding_id == item.id)
        .limit(101)
    ).all()
    if len(tasks) > 100:
        raise ValueError("Task bound exceeded")
    responses = session.scalars(
        select(models.ManagementResponse)
        .where(models.ManagementResponse.finding_id == item.id)
        .limit(1001)
    ).all()
    if len(responses) > 1000:
        raise ValueError("Response bound exceeded")
    contributors = {str(t.assigned_to_id) for t in tasks} | {str(r.author_id) for r in responses}
    events = session.scalars(
        select(models.AuditWorkflowEvent)
        .where(
            models.AuditWorkflowEvent.finding_id == item.id,
            models.AuditWorkflowEvent.action.in_(
                ["task_progress", "management_response", "remediation_upload", "finding_edit"]
            ),
        )
        .limit(10001)
    ).all()
    if len(events) > 10000:
        raise ValueError("Finding history bound exceeded")
    contributors |= {str(e.actor_id) for e in events}
    evidence = session.scalar(
        select(models.EvidenceRecord.id)
        .where(
            models.EvidenceRecord.finding_id == item.id,
            models.EvidenceRecord.kind.in_(["control", "attachment"]),
        )
        .limit(1)
    )
    return domain.Context(
        status=str(item.status),
        actor_id=str(actor.id),
        role=actor.role,
        creator_id=str(item.created_by_id),
        owner_id=str(item.owner_id),
        assigned_auditor=assigned(session, actor, eng),
        complete_profile=all(
            bool(v and str(v).strip())
            for v in (
                item.title,
                item.description,
                item.criteria,
                item.root_cause,
                item.business_consequence,
                item.recommendation,
                item.exposure_basis,
            )
        ),
        evidence_count=int(evidence is not None),
        responses=len(responses),
        tasks=len(tasks),
        submitted_tasks=sum(
            t.status == "completed"
            or (
                t.progress_percent == 100
                and t.submitted_at is not None
                and t.evidence_id is not None
            )
            for t in tasks
        ),
        verified_tasks=sum(
            t.status == "completed" and t.verified_by_id is not None and t.verified_at is not None
            for t in tasks
        ),
        closure_evidence=closure_evidence,
        contributors=frozenset(contributors),
    )


def writable(eng: models.AuditEngagement) -> None:
    if eng.status != "active":
        raise ValueError("An active engagement is required")


def create_engagement(
    session: Session, actor: Actor, data: dict[str, Any], reason: str, request_id: UUID
) -> models.AuditEngagement:
    if actor.role not in {"admin", "auditor"} or (
        actor.department_id and actor.department_id != data["department_id"]
    ):
        raise PermissionError("Admin or department auditor required")
    if actor.role == "auditor" and data["lead_id"] != actor.id:
        raise PermissionError("Auditor creates engagements led by self")
    department = session.get(models.Department, data["department_id"])
    if not department or not department.is_active:
        raise ValueError("Active department required")
    member(session, data["lead_id"], data["department_id"], "auditor")
    dataset = session.get(models.DatasetGenerationRun, data["dataset_id"])
    if not dataset or dataset.status != "ready":
        raise ValueError("Ready source dataset required")
    row = models.AuditEngagement(
        id=uuid4(), **data, status=AuditStatus.PLANNED, lock_version=1, workflow_version=1
    )
    session.add(row)
    session.flush()
    session.add(
        models.AuditAssignment(
            dataset_id=row.dataset_id, engagement_id=row.id, auditor_id=row.lead_id, active=True
        )
    )
    event(session, actor, row, "engagement_create", reason, {"status": "planned"}, request_id)
    return row


def configure_engagement(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    action: str,
    reason: str,
    request_id: UUID,
    auditor_id: UUID | None = None,
    active: bool = True,
) -> None:
    if actor.role != "admin" and (
        actor.role != "auditor" or actor.id != eng.lead_id or not assigned(session, actor, eng)
    ):
        raise PermissionError("Assigned lead auditor or admin required")
    if action == "assignment":
        if eng.status not in {"planned", "active"} or auditor_id is None:
            raise ValueError("Open engagement and auditor required")
        if active:
            member(session, auditor_id, eng.department_id, "auditor")
        if not active and auditor_id == eng.lead_id:
            raise ValueError("Lead assignment cannot be revoked")
        row = session.scalar(
            select(models.AuditAssignment).where(
                models.AuditAssignment.engagement_id == eng.id,
                models.AuditAssignment.auditor_id == auditor_id,
            )
        )
        if row is None:
            if not active:
                raise ValueError("Existing assignment required for revocation")
            if session.scalar(
                select(models.AuditAssignment.id)
                .where(models.AuditAssignment.engagement_id == eng.id)
                .offset(99)
                .limit(1)
            ):
                raise ValueError("At most 100 auditor assignments per engagement")
            row = models.AuditAssignment(
                dataset_id=eng.dataset_id, engagement_id=eng.id, auditor_id=auditor_id
            )
            session.add(row)
        row.active = active
        change = {"auditor_id": str(auditor_id), "active": active}
    else:
        allowed = {
            "activate": ("planned", "active"),
            "complete": ("active", "completed"),
            "cancel": ("planned", "cancelled"),
        }
        if action not in allowed or str(eng.status) != allowed[action][0]:
            raise ValueError("Invalid engagement transition")
        if action == "complete" and session.scalar(
            select(models.AuditFinding.id)
            .where(
                models.AuditFinding.engagement_id == eng.id, models.AuditFinding.status != "closed"
            )
            .limit(1)
        ):
            raise ValueError("Close every finding before completing engagement")
        before = str(eng.status)
        eng.status = AuditStatus(allowed[action][1])
        change = {"before": before, "after": str(eng.status)}
    event(session, actor, eng, f"engagement_{action}", reason, change, request_id)


def create_finding(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    data: dict[str, Any],
    reason: str,
    request_id: UUID,
) -> models.AuditFinding:
    writable(eng)
    if not assigned(session, actor, eng):
        raise PermissionError("Assigned auditor required to create findings")
    member(session, data["owner_id"], eng.department_id, "analyst")
    amount = domain.money(data["financial_exposure"], data["exposure_currency"])
    violation_id = data.pop("source_violation_id", None)
    violation = None
    if violation_id:
        violation = session.get(models.ControlViolation, violation_id)
        run = session.get(models.ControlExecutionRun, violation.run_id) if violation else None
        if (
            not violation
            or violation.dataset_id != eng.dataset_id
            or not run
            or run.status != "succeeded"
            or run.parameters["scope"].get("department_id") != str(eng.department_id)
        ):
            raise PermissionError("Succeeded department control violation required")
    data["financial_exposure"] = amount
    data["severity"] = Severity(data["severity"])
    item = models.AuditFinding(
        id=uuid4(),
        dataset_id=eng.dataset_id,
        engagement_id=eng.id,
        **data,
        source_violation_id=violation_id,
        created_by_id=actor.id,
        status=FindingStatus.DRAFT,
        reviewed_by_id=None,
        reviewed_at=None,
        assessment_id=None,
        lock_version=1,
        workflow_version=1,
    )
    session.add(item)
    session.flush()
    if violation:
        snapshot = {
            "violation_id": str(violation.id),
            "run_id": str(violation.run_id),
            "evidence": violation.evidence,
            "notice": "Detected exception; human audit judgment required",
        }
        payload = json.dumps(snapshot, sort_keys=True, default=str).encode()
        session.add(
            models.EvidenceRecord(
                dataset_id=eng.dataset_id,
                engagement_id=eng.id,
                finding_id=item.id,
                control_violation_id=violation.id,
                collected_by_id=actor.id,
                title="Original control exception",
                storage_key=f"control:{violation.id}",
                checksum=hashlib.sha256(payload).hexdigest(),
                kind="control",
                snapshot=snapshot,
            )
        )
    event(
        session,
        actor,
        eng,
        "finding_create",
        reason,
        {"status": "draft", "source_violation_id": str(violation_id) if violation_id else None},
        request_id,
        item,
    )
    return item


def attachment(
    session: Session, item: models.AuditFinding, evidence_id: UUID, purpose: str
) -> tuple[models.EvidenceRecord, models.EvidenceAttachment]:
    record = session.get(models.EvidenceRecord, evidence_id)
    blob = session.scalar(
        select(models.EvidenceAttachment).where(
            models.EvidenceAttachment.evidence_id == evidence_id
        )
    )
    if (
        not record
        or record.finding_id != item.id
        or record.dataset_id != item.dataset_id
        or not blob
        or blob.purpose != purpose
    ):
        raise ValueError("Correctly scoped original evidence attachment required")
    if hashlib.sha256(blob.content).hexdigest() != record.checksum:
        raise ValueError("Evidence integrity verification failed")
    return record, blob


def upload(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    item: models.AuditFinding,
    content: bytes,
    filename: str,
    media_type: str,
    purpose: str,
    request_id: UUID,
) -> models.EvidenceRecord:
    writable(eng)
    if item.status == "closed":
        raise ValueError("Closed finding evidence is immutable")
    ctx = context(session, actor, eng, item)
    if purpose in {"support", "validation"}:
        domain.auditor(ctx, independent=purpose == "validation")
        if purpose == "validation" and item.status != "validation":
            raise ValueError("Validation evidence belongs to validation phase")
    elif purpose == "remediation":
        task = session.scalar(
            select(models.RemediationAction.id)
            .where(
                models.RemediationAction.finding_id == item.id,
                models.RemediationAction.assigned_to_id == actor.id,
            )
            .limit(1)
        )
        if (
            actor.role != "analyst"
            or (actor.id != item.owner_id and task is None)
            or item.status != "remediation_in_progress"
        ):
            raise PermissionError("Responsible remediation user required")
    else:
        raise ValueError("Invalid evidence purpose")
    count = session.scalar(
        select(models.EvidenceRecord.id)
        .where(models.EvidenceRecord.finding_id == item.id)
        .offset(99)
        .limit(1)
    )
    if count:
        raise ValueError("At most 100 evidence records per finding")
    metadata = files.validate(content, filename, media_type)
    record = models.EvidenceRecord(
        id=uuid4(),
        dataset_id=eng.dataset_id,
        engagement_id=eng.id,
        finding_id=item.id,
        collected_by_id=actor.id,
        title=filename,
        storage_key=f"attachment:{uuid4()}",
        checksum=metadata["sha256"],
        kind="attachment",
        snapshot=metadata | {"purpose": purpose, "captured_engagement_version": eng.lock_version},
    )
    session.add(record)
    session.flush()
    session.add(
        models.EvidenceAttachment(
            evidence_id=record.id,
            filename=filename,
            media_type=metadata["media_type"],
            purpose=purpose,
            content=content,
        )
    )
    event(
        session,
        actor,
        eng,
        "remediation_upload" if purpose == "remediation" else "evidence_upload",
        "Original evidence uploaded",
        {"evidence_id": str(record.id), "sha256": record.checksum, "purpose": purpose},
        request_id,
        item,
    )
    return record


def response(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    item: models.AuditFinding,
    text: str,
    request_id: UUID,
) -> UUID:
    writable(eng)
    domain.manager(context(session, actor, eng, item))
    if item.status == "closed":
        raise ValueError("Closed finding responses are immutable")
    if session.scalar(
        select(models.ManagementResponse.id)
        .where(models.ManagementResponse.finding_id == item.id)
        .offset(999)
        .limit(1)
    ):
        raise ValueError("Management response bound exceeded")
    row = models.ManagementResponse(
        id=uuid4(),
        dataset_id=eng.dataset_id,
        finding_id=item.id,
        remediation_action_id=None,
        author_id=actor.id,
        response=text,
        responded_at=datetime.now(UTC),
    )
    session.add(row)
    event(
        session,
        actor,
        eng,
        "management_response",
        text,
        {"response_id": str(row.id)},
        request_id,
        item,
    )
    return row.id


def act(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    item: models.AuditFinding,
    action: str,
    reason: str,
    request_id: UUID,
    evidence_id: UUID | None = None,
) -> None:
    writable(eng)
    valid_evidence = False
    if action == "close" and evidence_id:
        record, _ = attachment(session, item, evidence_id, "validation")
        latest_verification = session.scalar(
            select(func.max(models.AuditWorkflowEvent.version)).where(
                models.AuditWorkflowEvent.finding_id == item.id,
                models.AuditWorkflowEvent.action == "task_verified",
            )
        )
        valid_evidence = record.collected_by_id == actor.id and domain.validation_fresh(
            (record.snapshot or {}).get("captured_engagement_version"), latest_verification
        )
    ctx = context(session, actor, eng, item, valid_evidence)
    before = str(item.status)
    after = domain.transition(ctx, action)
    item.status = FindingStatus(after)
    if action == "approve":
        item.reviewed_by_id, item.reviewed_at = actor.id, datetime.now(UTC)
    if action == "close":
        item.reviewed_by_id, item.reviewed_at, item.closure_evidence_id = (
            actor.id,
            datetime.now(UTC),
            evidence_id,
        )
    event(
        session,
        actor,
        eng,
        f"finding_{action}",
        reason,
        {
            "before": before,
            "after": after,
            "evidence_id": str(evidence_id) if evidence_id else None,
            "profile": finding_state(item),
            "response_ids": [
                str(r)
                for r in session.scalars(
                    select(models.ManagementResponse.id)
                    .where(models.ManagementResponse.finding_id == item.id)
                    .limit(1000)
                )
            ],
        },
        request_id,
        item,
    )


def create_task(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    item: models.AuditFinding,
    data: dict[str, Any],
    request_id: UUID,
) -> models.RemediationAction:
    writable(eng)
    domain.manager(context(session, actor, eng, item))
    if (
        item.status not in {"approved", "remediation_in_progress"}
        or data["due_date"] > item.due_date
    ):
        raise ValueError(
            "Approved/remediating finding and task deadline within finding deadline required"
        )
    member(session, data["assigned_to_id"], eng.department_id, "analyst")
    if session.scalar(
        select(models.RemediationAction.id)
        .where(models.RemediationAction.finding_id == item.id)
        .offset(99)
        .limit(1)
    ):
        raise ValueError("At most 100 tasks per finding")
    task = models.RemediationAction(
        id=uuid4(),
        dataset_id=eng.dataset_id,
        finding_id=item.id,
        **data,
        status=ActionStatus.OPEN,
        workflow_version=1,
        progress_percent=0,
        completed_at=None,
        evidence_id=None,
    )
    session.add(task)
    event(
        session,
        actor,
        eng,
        "task_create",
        data["description"],
        {"owner_id": str(task.assigned_to_id), "due_date": task.due_date.isoformat()},
        request_id,
        item,
        task,
    )
    return task


def task_progress(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    item: models.AuditFinding,
    task: models.RemediationAction,
    percent: int,
    reason: str,
    evidence_id: UUID | None,
    request_id: UUID,
) -> None:
    writable(eng)
    if task.finding_id != item.id or task.workflow_version != 1:
        raise ValueError("Task not in current finding workflow")
    has_evidence = False
    if evidence_id:
        attachment(session, item, evidence_id, "remediation")
        has_evidence = True
    domain.progress(
        actor.role,
        str(actor.id),
        str(task.assigned_to_id),
        str(item.owner_id),
        str(item.status),
        str(task.status),
        percent,
        has_evidence,
    )
    before = task.progress_percent
    task.progress_percent, task.status = percent, ActionStatus.IN_PROGRESS
    task.evidence_id, task.submitted_at = (
        (evidence_id, datetime.now(UTC)) if percent == 100 else (None, None)
    )
    event(
        session,
        actor,
        eng,
        "task_progress",
        reason,
        {
            "before": before,
            "after": percent,
            "evidence_id": str(evidence_id) if evidence_id else None,
        },
        request_id,
        item,
        task,
    )


def verify_task(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    item: models.AuditFinding,
    task: models.RemediationAction,
    accepted: bool,
    reason: str,
    request_id: UUID,
) -> None:
    writable(eng)
    domain.verify_task(
        context(session, actor, eng, item),
        str(task.assigned_to_id),
        task.progress_percent,
        task.submitted_at is not None,
        task.evidence_id is not None,
    )
    if (
        task.finding_id != item.id
        or item.status != "validation"
        or task.progress_percent != 100
        or not task.submitted_at
        or not task.evidence_id
        or task.status == "completed"
    ):
        raise ValueError("Submitted unverified task in validation required")
    attachment(session, item, task.evidence_id, "remediation")
    if accepted:
        task.status, task.completed_at = ActionStatus.COMPLETED, datetime.now(UTC)
        task.verified_by_id, task.verified_at = actor.id, task.completed_at
    else:
        task.submitted_at = None
        item.status = FindingStatus.REMEDIATION_IN_PROGRESS
    event(
        session,
        actor,
        eng,
        "task_verified" if accepted else "task_rejected",
        reason,
        {"accepted": accepted, "progress_percent": task.progress_percent},
        request_id,
        item,
        task,
    )


def finding_state(item: models.AuditFinding) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "engagement_id": str(item.engagement_id),
        "dataset_id": str(item.dataset_id),
        "title": item.title,
        "condition": item.description,
        "criteria": item.criteria,
        "root_cause": item.root_cause,
        "business_consequence": item.business_consequence,
        "financial_exposure": str(item.financial_exposure)
        if item.financial_exposure is not None
        else None,
        "exposure_currency": item.exposure_currency,
        "exposure_basis": item.exposure_basis,
        "risk_rating": str(item.severity),
        "recommendation": item.recommendation,
        "control_owner_id": str(item.owner_id),
        "deadline": item.due_date.isoformat(),
        "status": str(item.status),
        "finding_version": item.lock_version,
        "legacy": item.workflow_version != 1,
        "source_violation_id": str(item.source_violation_id) if item.source_violation_id else None,
    }


def edit_finding(
    session: Session,
    actor: Actor,
    eng: models.AuditEngagement,
    item: models.AuditFinding,
    data: dict[str, Any],
    reason: str,
    request_id: UUID,
) -> None:
    writable(eng)
    domain.auditor(context(session, actor, eng, item))
    if item.status != "draft":
        raise ValueError(
            "Only drafts can be edited; return under-review findings to draft explicitly"
        )
    member(session, data["owner_id"], eng.department_id, "analyst")
    data["financial_exposure"] = domain.money(data["financial_exposure"], data["exposure_currency"])
    data["severity"] = Severity(data["severity"])
    before = finding_state(item)
    for key, value in data.items():
        setattr(item, key, value)
    event(
        session,
        actor,
        eng,
        "finding_edit",
        reason,
        {"before": before, "after": finding_state(item)},
        request_id,
        item,
    )
