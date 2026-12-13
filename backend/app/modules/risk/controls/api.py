from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import models
from app.core.database import get_session
from app.core.enums import RunStatus

from .access import Actor, allowed_run, can_review, principal
from .engine import Result, Scope, exposure
from .registry import REGISTRY
from .service import audit, enqueue, load_snapshot

PRINCIPAL = Depends(principal)
SESSION = Depends(get_session)

router = APIRouter(prefix="/api/v1", tags=["controls"])


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: UUID
    controls: list[str] = Field(min_length=1, max_length=20)
    start: date
    end: date
    as_of: datetime
    department_id: UUID | None = None
    parameters: dict[str, dict[str, Any]] = Field(default_factory=dict)


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["confirmed", "dismissed", "needs_information"]
    rationale: str = Field(min_length=1, max_length=2000)
    previous_review_id: UUID | None = None


def get_job(session: Session, actor: Actor, rid: UUID) -> models.ControlExecutionRun:
    job = session.get(models.ControlExecutionRun, rid)
    if not job:
        raise HTTPException(404, "Run not found")
    try:
        allowed_run(actor, job)
    except PermissionError as exc:
        raise HTTPException(404, "Run not found") from exc
    return job


def get_exception(
    session: Session, actor: Actor, violation_id: UUID
) -> tuple[models.ControlViolation, models.ControlExecutionRun]:
    item = session.get(models.ControlViolation, violation_id)
    if not item:
        raise HTTPException(404, "Exception not found")
    job = get_job(session, actor, item.run_id)
    return item, job


@router.get("/controls")
def controls(actor: Actor = PRINCIPAL) -> Any:
    return [c.payload() for c in REGISTRY.values()]


@router.post("/control-runs", status_code=202)
def queue(body: RunRequest, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    try:
        department = (
            str(body.department_id)
            if body.department_id
            else (str(actor.department_id) if actor.department_id else None)
        )
        scope = Scope(body.start, body.end, body.as_of, department)
        return {
            "run_ids": enqueue(
                session, actor, body.dataset_id, scope, body.controls, body.parameters
            )
        }
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except (ValueError, KeyError) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/control-runs")
def history(
    dataset_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    query = select(models.ControlExecutionRun).where(
        models.ControlExecutionRun.dataset_id == dataset_id
    )
    if actor.department_id:
        query = query.where(
            models.ControlExecutionRun.parameters["scope"]["department_id"].astext
            == str(actor.department_id)
        )
    rows = session.scalars(
        query.order_by(models.ControlExecutionRun.created_at.desc(), models.ControlExecutionRun.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        {
            "id": r.id,
            "status": r.status,
            "definition_id": r.control_definition_id,
            "started_at": r.started_at,
            "completed_at": r.completed_at,
        }
        for r in rows
    ]


@router.get("/control-runs/exposure")
def aggregate_exposure(
    run_ids: Annotated[list[UUID], Query(min_length=1, max_length=20)],
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    jobs = [get_job(session, actor, rid) for rid in run_ids]
    first = jobs[0]
    if any(
        j.status != "succeeded"
        or j.dataset_id != first.dataset_id
        or j.parameters["scope"] != first.parameters["scope"]
        for j in jobs
    ):
        raise HTTPException(422, "Completed runs with the same snapshot and scope required")
    sc = first.parameters["scope"]
    snapshot = load_snapshot(
        session,
        first.dataset_id,
        Scope(
            date.fromisoformat(sc["start"]),
            date.fromisoformat(sc["end"]),
            datetime.fromisoformat(sc["as_of"]),
            sc["department_id"],
        ),
    )
    items = session.scalars(
        select(models.ControlViolation).where(models.ControlViolation.run_id.in_(run_ids))
    )
    result = Result("aggregate", exceptions=[v.evidence for v in items])
    return exposure(snapshot, [result])


@router.get("/control-runs/{run_id}")
def detail(run_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    job = get_job(session, actor, run_id)
    summary = {k: v for k, v in job.summary.items() if k != "not_evaluated"}
    summary["not_evaluated_count"] = len(job.summary.get("not_evaluated", []))
    return {"id": job.id, "status": job.status, "parameters": job.parameters, "summary": summary}


@router.get("/control-runs/{run_id}/results")
def results(
    run_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    get_job(session, actor, run_id)
    items = session.scalars(
        select(models.ControlViolation)
        .where(models.ControlViolation.run_id == run_id)
        .order_by(models.ControlViolation.result_key)
        .offset(offset)
        .limit(limit)
    )
    return [
        {
            "id": v.id,
            "severity": v.severity,
            "description": v.description,
            "target_table": v.evidence["target_table"],
            "target_id": v.evidence["target_id"],
            "conclusion": v.evidence["conclusion"],
        }
        for v in items
    ]


@router.get("/control-runs/{run_id}/coverage")
def coverage(
    run_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    job = get_job(session, actor, run_id)
    return job.summary.get("not_evaluated", [])[offset : offset + limit]


@router.get("/control-exceptions/{exception_id}/evidence")
def evidence(exception_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    if actor.role == "viewer":
        raise HTTPException(403, "Evidence access denied")
    item, job = get_exception(session, actor, exception_id)
    return {
        "exception_id": item.id,
        "evidence": item.evidence,
        "parameters": job.parameters,
        "definition_id": job.control_definition_id,
    }


@router.get("/control-exceptions/{exception_id}/reviews")
def reviews(exception_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    get_exception(session, actor, exception_id)
    rows = session.scalars(
        select(models.ControlExceptionReview)
        .where(models.ControlExceptionReview.violation_id == exception_id)
        .order_by(
            models.ControlExceptionReview.created_at.desc(), models.ControlExceptionReview.id.desc()
        )
        .limit(100)
    )
    return [
        {
            "id": r.id,
            "reviewer_id": r.reviewer_id,
            "decision": r.decision,
            "rationale": r.rationale,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/control-exceptions/{exception_id}/reviews", status_code=201)
def review(
    exception_id: UUID, body: ReviewRequest, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    item, job = get_exception(session, actor, exception_id)
    try:
        can_review(actor, job)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    if not body.rationale.strip():
        raise HTTPException(422, "Review rationale required")
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"review:{exception_id}"},
    )
    previous = session.scalar(
        select(models.ControlExceptionReview)
        .where(models.ControlExceptionReview.violation_id == exception_id)
        .order_by(
            models.ControlExceptionReview.created_at.desc(), models.ControlExceptionReview.id.desc()
        )
        .limit(1)
    )
    if (previous.id if previous else None) != body.previous_review_id:
        raise HTTPException(409, "Review changed; reload latest disposition")
    row = models.ControlExceptionReview(
        id=uuid4(),
        dataset_id=item.dataset_id,
        violation_id=item.id,
        reviewer_id=actor.id,
        decision=body.decision,
        rationale=body.rationale.strip(),
        created_at=datetime.now(UTC),
    )
    session.add(row)
    audit(session, actor, item.dataset_id, "control.review", item.id)
    session.commit()
    return {"id": row.id, "decision": row.decision}


@router.post("/control-runs/{run_id}/retry", status_code=202)
def retry(run_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    job = get_job(session, actor, run_id)
    if actor.role not in {"admin", "analyst"} or (
        actor.role != "admin" and actor.id != job.requested_by_id
    ):
        raise HTTPException(403, "Run retry denied")
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"controls-retry:{run_id}"},
    )
    session.refresh(job, with_for_update=True)
    if job.status != "failed":
        raise HTTPException(409, "Only failed runs may be retried")
    job.status, job.started_at, job.completed_at, job.summary = RunStatus.QUEUED, None, None, {}
    audit(session, actor, job.dataset_id, "control.retry", job.id)
    session.commit()
    return {"run_id": job.id, "status": "queued"}
