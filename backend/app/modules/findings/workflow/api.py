import asyncio
from datetime import date
from typing import Annotated, Any, Literal, NoReturn
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.database import get_session
from app.modules.findings.workflow import domain, files, service
from app.modules.risk.controls.access import Actor, principal, resolve_actor

router = APIRouter(prefix="/api/v1/audits", tags=["audit findings and remediation"])
PRINCIPAL, SESSION = Depends(principal), Depends(get_session)
Text = Annotated[str, Field(min_length=1, max_length=4000, pattern=r"\S")]
Version = Annotated[int, Field(ge=1, strict=True)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateEngagement(Body):
    dataset_id: UUID
    department_id: UUID
    lead_id: UUID
    code: str = Field(min_length=1, max_length=40, pattern=r"^[A-Z0-9][A-Z0-9_-]*$")
    title: str = Field(min_length=1, max_length=200, pattern=r"\S")
    scope: Text
    objectives: Text
    business_processes: list[Annotated[str, Field(min_length=1, max_length=160, pattern=r"\S")]] = (
        Field(min_length=1, max_length=20)
    )
    period_start: date
    period_end: date
    rationale: Text

    @model_validator(mode="after")
    def dates(self) -> "CreateEngagement":
        if self.period_start > self.period_end:
            raise ValueError("Engagement dates must increase")
        return self


class EngagementAction(Body):
    version: Version
    action: Literal["activate", "complete", "cancel", "assignment"]
    auditor_id: UUID | None = None
    active: bool = True
    rationale: Text


class Profile(Body):
    title: str = Field(min_length=1, max_length=200, pattern=r"\S")
    description: Text = Field(alias="condition")
    criteria: Text
    root_cause: Text
    business_consequence: Text
    financial_exposure: str | None = Field(max_length=24)
    exposure_currency: str | None = Field(pattern=r"^[A-Z]{3}$")
    exposure_basis: Text
    severity: Literal["low", "medium", "high", "critical"] = Field(alias="risk_rating")
    recommendation: Text
    owner_id: UUID = Field(alias="control_owner_id")
    due_date: date = Field(alias="deadline")

    @model_validator(mode="after")
    def estimate(self) -> "Profile":
        domain.money(self.financial_exposure, self.exposure_currency)
        return self


class CreateFinding(Profile):
    version: Version
    rationale: Text
    source_violation_id: UUID | None = None


class EditFinding(Profile):
    version: Version
    rationale: Text


class FindingAction(Body):
    version: Version
    action: Literal[
        "submit",
        "approve",
        "return_to_draft",
        "start_remediation",
        "request_validation",
        "return_for_remediation",
        "close",
    ]
    rationale: Text
    evidence_id: UUID | None = None


class TaskRequest(Body):
    version: Version
    assigned_to_id: UUID
    description: Text
    due_date: date


class ProgressRequest(Body):
    version: Version
    progress: int = Field(ge=0, le=100, strict=True)
    rationale: Text
    evidence_id: UUID | None = None


class VerifyRequest(Body):
    version: Version
    accepted: bool = Field(strict=True)
    rationale: Text


class ResponseRequest(Body):
    version: Version
    response: Text


def rid(request: Request) -> UUID:
    return UUID(request.state.request_id)


def failed(session: Session, exc: Exception) -> NoReturn:
    session.rollback()
    if isinstance(exc, PermissionError):
        raise HTTPException(403, "Audit action not permitted") from exc
    if isinstance(exc, IntegrityError):
        raise HTTPException(409, "Duplicate or inconsistent audit record") from exc
    raise HTTPException(422, str(exc)) from exc


def eng_payload(eng: models.AuditEngagement) -> dict[str, Any]:
    return {
        "id": str(eng.id),
        "dataset_id": str(eng.dataset_id),
        "department_id": str(eng.department_id) if eng.department_id else None,
        "code": eng.code,
        "title": eng.title,
        "scope": eng.scope,
        "objectives": eng.objectives,
        "business_processes": eng.business_processes,
        "lead_id": str(eng.lead_id),
        "start": eng.period_start,
        "end": eng.period_end,
        "status": str(eng.status),
        "version": eng.lock_version,
        "legacy": eng.workflow_version != 1,
    }


@router.post("/engagements", status_code=201)
def create_engagement(
    body: CreateEngagement, request: Request, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    try:
        return eng_payload(
            service.create_engagement(
                session, actor, body.model_dump(exclude={"rationale"}), body.rationale, rid(request)
            )
        )
    except (ValueError, PermissionError, IntegrityError) as exc:
        failed(session, exc)


@router.get("/engagements")
def engagements(
    dataset_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    query = select(models.AuditEngagement).where(models.AuditEngagement.dataset_id == dataset_id)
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
    return [
        eng_payload(e)
        for e in session.scalars(
            query.order_by(models.AuditEngagement.code, models.AuditEngagement.id)
            .offset(offset)
            .limit(limit)
        )
    ]


@router.get("/engagements/{engagement_id}")
def engagement(engagement_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    eng = service.engagement(session, actor, engagement_id)
    return {
        **eng_payload(eng),
        "assigned_auditors": [
            {"id": str(a.auditor_id), "active": a.active}
            for a in session.scalars(
                select(models.AuditAssignment)
                .where(models.AuditAssignment.engagement_id == eng.id)
                .order_by(models.AuditAssignment.auditor_id)
                .limit(100)
            )
        ],
    }


@router.post("/engagements/{engagement_id}/actions")
def engagement_action(
    engagement_id: UUID,
    body: EngagementAction,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    eng = service.engagement(session, actor, engagement_id, body.version)
    try:
        service.configure_engagement(
            session,
            actor,
            eng,
            body.action,
            body.rationale,
            rid(request),
            body.auditor_id,
            body.active,
        )
        return eng_payload(eng)
    except (ValueError, PermissionError, IntegrityError) as exc:
        failed(session, exc)


@router.post("/engagements/{engagement_id}/findings", status_code=201)
def create_finding(
    engagement_id: UUID,
    body: CreateFinding,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    eng = service.engagement(session, actor, engagement_id, body.version)
    try:
        item = service.create_finding(
            session,
            actor,
            eng,
            body.model_dump(exclude={"version", "rationale"}),
            body.rationale,
            rid(request),
        )
        return {**service.finding_state(item), "engagement_version": eng.lock_version}
    except (ValueError, PermissionError, IntegrityError) as exc:
        failed(session, exc)


@router.get("/engagements/{engagement_id}/findings")
def findings(
    engagement_id: UUID,
    as_of: date,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    service.engagement(session, actor, engagement_id)
    query = select(models.AuditFinding).where(models.AuditFinding.engagement_id == engagement_id)
    if actor.role == "analyst":
        query = query.where(
            (models.AuditFinding.owner_id == actor.id)
            | models.AuditFinding.id.in_(
                select(models.RemediationAction.finding_id).where(
                    models.RemediationAction.assigned_to_id == actor.id
                )
            )
        )
    if actor.role == "viewer":
        query = query.where(
            models.AuditFinding.status.in_(
                ["approved", "remediation_in_progress", "validation", "closed"]
            )
        )
    return [
        {
            **service.finding_state(f),
            "overdue": domain.overdue(f.due_date, as_of, f.status == "closed"),
        }
        for f in session.scalars(
            query.order_by(models.AuditFinding.created_at, models.AuditFinding.id)
            .offset(offset)
            .limit(limit)
        )
    ]


@router.get("/findings/{finding_id}")
def detail(
    finding_id: UUID, as_of: date, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    eng, item = service.finding(session, actor, finding_id)
    response = session.scalar(
        select(models.ManagementResponse)
        .where(models.ManagementResponse.finding_id == item.id)
        .order_by(
            models.ManagementResponse.responded_at.desc(), models.ManagementResponse.id.desc()
        )
        .limit(1)
    )
    return {
        **service.finding_state(item),
        "engagement_version": eng.lock_version,
        "management_response": {
            "id": str(response.id),
            "text": response.response,
            "author_id": str(response.author_id),
        }
        if response
        else None,
        "overdue": domain.overdue(item.due_date, as_of, item.status == "closed"),
    }


@router.put("/findings/{finding_id}")
def edit(
    finding_id: UUID,
    body: EditFinding,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    eng, item = service.finding(session, actor, finding_id, body.version)
    try:
        service.edit_finding(
            session,
            actor,
            eng,
            item,
            body.model_dump(exclude={"version", "rationale"}),
            body.rationale,
            rid(request),
        )
        return {**service.finding_state(item), "engagement_version": eng.lock_version}
    except (ValueError, PermissionError, IntegrityError) as exc:
        failed(session, exc)


@router.post("/findings/{finding_id}/actions")
def action(
    finding_id: UUID,
    body: FindingAction,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    eng, item = service.finding(session, actor, finding_id, body.version)
    try:
        service.act(
            session, actor, eng, item, body.action, body.rationale, rid(request), body.evidence_id
        )
        return {**service.finding_state(item), "engagement_version": eng.lock_version}
    except (ValueError, PermissionError, IntegrityError) as exc:
        failed(session, exc)


@router.post("/findings/{finding_id}/responses", status_code=201)
def response(
    finding_id: UUID,
    body: ResponseRequest,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    eng, item = service.finding(session, actor, finding_id, body.version)
    try:
        return {
            "id": str(service.response(session, actor, eng, item, body.response, rid(request))),
            "engagement_version": eng.lock_version,
        }
    except (ValueError, PermissionError, IntegrityError) as exc:
        failed(session, exc)


@router.get("/findings/{finding_id}/responses")
def responses(
    finding_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    service.finding(session, actor, finding_id)
    return [
        {"id": str(r.id), "text": r.response, "author_id": str(r.author_id), "at": r.responded_at}
        for r in session.scalars(
            select(models.ManagementResponse)
            .where(models.ManagementResponse.finding_id == finding_id)
            .order_by(
                models.ManagementResponse.responded_at.desc(), models.ManagementResponse.id.desc()
            )
            .offset(offset)
            .limit(limit)
        )
    ]


@router.post(
    "/findings/{finding_id}/evidence",
    status_code=201,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "text/plain": {"schema": {"type": "string", "format": "binary"}},
                "text/csv": {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
async def upload(
    finding_id: UUID,
    request: Request,
    version: Version,
    filename: str = Query(min_length=1, max_length=160),
    purpose: Literal["support", "remediation", "validation"] = "support",
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    eng, item = service.finding(session, actor, finding_id, version)
    if actor.role not in {"auditor", "analyst"}:
        raise HTTPException(403, "Evidence upload permission required")
    data = bytearray()
    try:
        async with asyncio.timeout(15):
            async for chunk in request.stream():
                if len(data) + len(chunk) > files.MAX_BYTES:
                    raise HTTPException(413, "Evidence exceeds 5 MiB")
                data.extend(chunk)
    except TimeoutError as exc:
        raise HTTPException(408, "Evidence upload exceeded 15 seconds") from exc
    try:
        session.expire_all()
        actor = resolve_actor(session, actor.id)
        eng, item = service.finding(session, actor, finding_id, version)
        record = service.upload(
            session,
            actor,
            eng,
            item,
            bytes(data),
            filename,
            request.headers.get("content-type", ""),
            purpose,
            rid(request),
        )
        return {
            "id": str(record.id),
            "checksum": record.checksum,
            "metadata": record.snapshot,
            "engagement_version": eng.lock_version,
        }
    except (ValueError, PermissionError, IntegrityError) as exc:
        failed(session, exc)


@router.get("/findings/{finding_id}/evidence")
def evidence(
    finding_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    service.finding(session, actor, finding_id)
    if actor.role == "viewer":
        raise HTTPException(403, "Evidence access required")
    return [
        {
            "id": str(e.id),
            "kind": e.kind,
            "title": e.title,
            "checksum": e.checksum,
            "metadata": e.snapshot,
            "uploaded_by": str(e.collected_by_id),
            "at": e.created_at,
        }
        for e in session.scalars(
            select(models.EvidenceRecord)
            .where(models.EvidenceRecord.finding_id == finding_id)
            .order_by(models.EvidenceRecord.created_at, models.EvidenceRecord.id)
            .offset(offset)
            .limit(limit)
        )
    ]


@router.get("/findings/{finding_id}/evidence/{evidence_id}/content")
def download(
    finding_id: UUID, evidence_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Response:
    service.finding(session, actor, finding_id)
    if actor.role == "viewer":
        raise HTTPException(403, "Evidence access required")
    record = session.get(models.EvidenceRecord, evidence_id)
    if not record or record.finding_id != finding_id:
        raise HTTPException(404, "Evidence not found")
    blob = session.scalar(
        select(models.EvidenceAttachment).where(
            models.EvidenceAttachment.evidence_id == evidence_id
        )
    )
    if not blob:
        raise HTTPException(404, "Attachment not found")
    try:
        service.attachment(
            session, session.get(models.AuditFinding, finding_id), evidence_id, blob.purpose
        )
    except ValueError as exc:
        failed(session, exc)
    return Response(
        blob.content,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(blob.filename, safe=""),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.post("/findings/{finding_id}/tasks", status_code=201)
def task(
    finding_id: UUID,
    body: TaskRequest,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    eng, item = service.finding(session, actor, finding_id, body.version)
    try:
        row = service.create_task(
            session, actor, eng, item, body.model_dump(exclude={"version"}), rid(request)
        )
        return {"id": str(row.id), "engagement_version": eng.lock_version}
    except (ValueError, PermissionError, IntegrityError) as exc:
        failed(session, exc)


@router.get("/findings/{finding_id}/tasks")
def tasks(
    finding_id: UUID, as_of: date, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    service.finding(session, actor, finding_id)
    return [
        {
            "id": str(t.id),
            "responsible_owner_id": str(t.assigned_to_id),
            "description": t.description,
            "due_date": t.due_date,
            "progress": t.progress_percent,
            "status": str(t.status),
            "submitted_at": t.submitted_at,
            "evidence_id": str(t.evidence_id) if t.evidence_id else None,
            "verified_by": str(t.verified_by_id) if t.verified_by_id else None,
            "verified_at": t.verified_at,
            "overdue": domain.overdue(t.due_date, as_of, t.status == "completed"),
        }
        for t in session.scalars(
            select(models.RemediationAction)
            .where(models.RemediationAction.finding_id == finding_id)
            .order_by(models.RemediationAction.due_date, models.RemediationAction.id)
            .limit(100)
        )
    ]


def get_task(session: Session, finding_id: UUID, task_id: UUID) -> models.RemediationAction:
    task = session.get(models.RemediationAction, task_id)
    if not task or task.finding_id != finding_id:
        raise HTTPException(404, "Task not found")
    return task


@router.post("/findings/{finding_id}/tasks/{task_id}/progress")
def progress(
    finding_id: UUID,
    task_id: UUID,
    body: ProgressRequest,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    eng, item = service.finding(session, actor, finding_id, body.version)
    try:
        service.task_progress(
            session,
            actor,
            eng,
            item,
            get_task(session, finding_id, task_id),
            body.progress,
            body.rationale,
            body.evidence_id,
            rid(request),
        )
        return {"engagement_version": eng.lock_version}
    except (ValueError, PermissionError, IntegrityError) as exc:
        failed(session, exc)


@router.post("/findings/{finding_id}/tasks/{task_id}/verification")
def verify(
    finding_id: UUID,
    task_id: UUID,
    body: VerifyRequest,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    eng, item = service.finding(session, actor, finding_id, body.version)
    try:
        service.verify_task(
            session,
            actor,
            eng,
            item,
            get_task(session, finding_id, task_id),
            body.accepted,
            body.rationale,
            rid(request),
        )
        return {"engagement_version": eng.lock_version}
    except (ValueError, PermissionError, IntegrityError) as exc:
        failed(session, exc)


@router.get("/findings/{finding_id}/history")
def history(
    finding_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    service.finding(session, actor, finding_id)
    return [
        {
            "id": str(e.id),
            "action": e.action,
            "actor_id": str(e.actor_id),
            "version": e.version,
            "at": e.created_at,
            "rationale": e.rationale,
            "changes": e.changes,
            "task_id": str(e.task_id) if e.task_id else None,
        }
        for e in session.scalars(
            select(models.AuditWorkflowEvent)
            .where(models.AuditWorkflowEvent.finding_id == finding_id)
            .order_by(models.AuditWorkflowEvent.version.desc())
            .offset(offset)
            .limit(limit)
        )
    ]


@router.get("/engagements/{engagement_id}/history")
def engagement_history(
    engagement_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    service.engagement(session, actor, engagement_id)
    if actor.role not in {"admin", "auditor"}:
        raise HTTPException(403, "Audit team history access required")
    return [
        {
            "id": str(e.id),
            "action": e.action,
            "actor_id": str(e.actor_id),
            "version": e.version,
            "at": e.created_at,
            "rationale": e.rationale,
            "changes": e.changes,
            "finding_id": str(e.finding_id) if e.finding_id else None,
        }
        for e in session.scalars(
            select(models.AuditWorkflowEvent)
            .where(models.AuditWorkflowEvent.engagement_id == engagement_id)
            .order_by(models.AuditWorkflowEvent.version.desc())
            .offset(offset)
            .limit(limit)
        )
    ]
