import asyncio
from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app import models
from app.core.database import get_session
from app.modules.risk.controls.access import Actor, principal

from .parsing import MAX_BYTES, FileRejected, parse
from .quality import FIELDS, RULES, VERSION, Policy, authorize_review, authorize_upload
from .service import audit, get_run, get_upload, lock, run_validation, store_upload

router = APIRouter(prefix="/api/v1/data-quality", tags=["data quality"])
ACTOR = Depends(principal)
SESSION = Depends(get_session)


class ValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    as_of: date
    enabled: list[str] | None = Field(default=None, min_length=1, max_length=18)
    currencies: list[str] = Field(default=["USD", "EUR", "GBP", "INR"], min_length=1, max_length=50)
    max_age_days: int = Field(default=366, ge=0, le=36500)
    amount_tolerance: str = Field(default="0.0000", max_length=24)


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["confirmed_invalid", "accepted_for_investigation", "needs_information"]
    rationale: str = Field(min_length=1, max_length=2000)
    previous_review_id: UUID | None = None


def require_writer(actor: Actor) -> None:
    try:
        authorize_upload(actor.role)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc


@router.get("/rules")
def rules(actor: Actor = ACTOR) -> Any:
    return {
        "version": VERSION,
        "fields": FIELDS,
        "rules": [
            {"id": code, "dimension": dimension, "name": name}
            for code, (dimension, name) in RULES.items()
        ],
    }


@router.post(
    "/uploads",
    status_code=201,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                mime: {"schema": {"type": "string", "format": "binary"}}
                for mime in (
                    "text/csv",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        }
    },
)
async def upload(
    request: Request,
    dataset_id: UUID,
    filename: str = Query(max_length=160),
    actor: Actor = ACTOR,
    session: Session = SESSION,
) -> Any:
    require_writer(actor)
    data = bytearray()
    try:
        async with asyncio.timeout(15):
            async for chunk in request.stream():
                if len(data) + len(chunk) > MAX_BYTES:
                    audit(session, actor, None, "quality.file_rejected", uuid4(), "failure")
                    session.commit()
                    raise HTTPException(413, "Upload exceeds 5 MiB")
                data.extend(chunk)
    except TimeoutError as exc:
        raise HTTPException(408, "Upload timed out") from exc
    try:
        parsed = await run_in_threadpool(
            parse, bytes(data), filename, request.headers.get("content-type", "")
        )
        session.expire_all()
        actor = await run_in_threadpool(principal, request, session)
        uid = await run_in_threadpool(
            store_upload, session, actor, dataset_id, bytes(data), filename, parsed
        )
    except FileRejected as exc:
        # Unsafe files are not stored; record safe rejection metadata only.
        audit(session, actor, None, "quality.file_rejected", uuid4(), "failure")
        session.commit()
        raise HTTPException(422, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    return {"id": uid, "status": "staged", "records": len(parsed.rows)}


@router.get("/uploads/{upload_id}/lineage")
def lineage(upload_id: UUID, actor: Actor = ACTOR, session: Session = SESSION) -> Any:
    row = get_upload(session, actor, upload_id)
    return {
        "id": row.id,
        "dataset_id": row.dataset_id,
        "file_hash": row.file_hash,
        "ingested_at": row.created_at,
        "uploaded_by_id": row.uploaded_by_id,
        "department_id": row.department_id,
        "format": row.format,
        "manifest": row.manifest,
    }


@router.post("/uploads/{upload_id}/validations", status_code=201)
def run(
    upload_id: UUID, body: ValidationRequest, actor: Actor = ACTOR, session: Session = SESSION
) -> Any:
    require_writer(actor)
    row = get_upload(session, actor, upload_id)
    try:
        values = body.model_dump(exclude_none=True)
        values["as_of"] = body.as_of.isoformat()
        if "enabled" in values:
            values["enabled"] = tuple(values["enabled"])
        values["currencies"] = tuple(values["currencies"])
        job = run_validation(session, actor, row, Policy(**values))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"id": job.id, "summary": {k: v for k, v in job.report.items() if k != "exceptions"}}


@router.get("/uploads/{upload_id}/validations")
def history(
    upload_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
    actor: Actor = ACTOR,
    session: Session = SESSION,
) -> Any:
    get_upload(session, actor, upload_id)
    rows = session.scalars(
        select(models.QualityValidationRun)
        .where(models.QualityValidationRun.upload_id == upload_id)
        .order_by(models.QualityValidationRun.created_at.desc(), models.QualityValidationRun.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        {
            "id": r.id,
            "created_at": r.created_at,
            "score": r.report["score"],
            "coverage_percent": r.report["coverage_percent"],
        }
        for r in rows
    ]


@router.get("/validations/{run_id}/summary")
def summary(run_id: UUID, actor: Actor = ACTOR, session: Session = SESSION) -> Any:
    job = get_run(session, actor, run_id)
    return {
        "id": job.id,
        "upload_id": job.upload_id,
        "created_at": job.created_at,
        **{k: v for k, v in job.report.items() if k != "exceptions"},
    }


@router.get("/validations/{run_id}/rejected-records")
def rejected(
    run_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
    actor: Actor = ACTOR,
    session: Session = SESSION,
) -> Any:
    if actor.role == "viewer":
        raise HTTPException(403, "Raw evidence access denied")
    job = get_run(session, actor, run_id)
    source = get_upload(session, actor, job.upload_id)
    items = [e for e in job.report["exceptions"] if e["failed_rules"]]
    return [
        {**e, "payload": source.rows[e["row_number"] - 2]} for e in items[offset : offset + limit]
    ]


@router.get("/validations/{run_id}/exceptions")
def exceptions(
    run_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
    actor: Actor = ACTOR,
    session: Session = SESSION,
) -> Any:
    return get_run(session, actor, run_id).report["exceptions"][offset : offset + limit]


@router.get("/trends")
def trends(
    dataset_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
    actor: Actor = ACTOR,
    session: Session = SESSION,
) -> Any:
    query = (
        select(models.QualityValidationRun, models.IngestionUpload.id)
        .join(
            models.IngestionUpload,
            models.QualityValidationRun.upload_id == models.IngestionUpload.id,
        )
        .where(models.IngestionUpload.dataset_id == dataset_id)
    )
    if actor.department_id:
        query = query.where(models.IngestionUpload.department_id == actor.department_id)
    return [
        {
            "run_id": r.id,
            "upload_id": uid,
            "validated_at": r.created_at,
            "score": r.report["score"],
            "coverage_percent": r.report["coverage_percent"],
            "policy": r.report["policy"],
            "records_validated": r.report["records_validated"],
            "errors_detected": r.report["errors_detected"],
            "version": r.report["version"],
        }
        for r, uid in session.execute(
            query.order_by(models.QualityValidationRun.created_at, models.QualityValidationRun.id)
            .offset(offset)
            .limit(limit)
        )
    ]


@router.get("/validations/{run_id}/rows/{row_number}/reviews")
def reviews(run_id: UUID, row_number: int, actor: Actor = ACTOR, session: Session = SESSION) -> Any:
    get_run(session, actor, run_id)
    rows = session.scalars(
        select(models.QualityExceptionReview)
        .where(
            models.QualityExceptionReview.run_id == run_id,
            models.QualityExceptionReview.row_number == row_number,
        )
        .order_by(
            models.QualityExceptionReview.created_at.desc(), models.QualityExceptionReview.id.desc()
        )
        .limit(100)
    )
    return [
        {
            "id": r.id,
            "decision": r.decision,
            "rationale": r.rationale,
            "reviewer_id": r.reviewer_id,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/validations/{run_id}/rows/{row_number}/reviews", status_code=201)
def review(
    run_id: UUID,
    row_number: int,
    body: ReviewRequest,
    actor: Actor = ACTOR,
    session: Session = SESSION,
) -> Any:
    job = get_run(session, actor, run_id)
    source = get_upload(session, actor, job.upload_id)
    try:
        authorize_review(
            actor.role, str(actor.id), str(source.uploaded_by_id), str(job.requested_by_id)
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    if not any(e["row_number"] == row_number for e in job.report["exceptions"]):
        raise HTTPException(404, "Exception row not found")
    if not body.rationale.strip():
        raise HTTPException(422, "Review rationale required")
    lock(session, f"quality-review:{run_id}:{row_number}")
    previous = session.scalar(
        select(models.QualityExceptionReview)
        .where(
            models.QualityExceptionReview.run_id == run_id,
            models.QualityExceptionReview.row_number == row_number,
        )
        .order_by(
            models.QualityExceptionReview.created_at.desc(), models.QualityExceptionReview.id.desc()
        )
        .limit(1)
    )
    if (previous.id if previous else None) != body.previous_review_id:
        raise HTTPException(409, "Review changed; reload latest disposition")
    row = models.QualityExceptionReview(
        id=uuid4(),
        run_id=run_id,
        reviewer_id=actor.id,
        row_number=row_number,
        decision=body.decision,
        rationale=body.rationale.strip(),
        created_at=datetime.now(UTC),
    )
    session.add(row)
    audit(session, actor, source.dataset_id, "quality.review", row.id)
    session.commit()
    return {"id": row.id, "decision": row.decision, "source_unchanged": True}
