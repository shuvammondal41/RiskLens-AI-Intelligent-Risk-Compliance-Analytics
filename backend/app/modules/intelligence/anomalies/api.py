from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import models
from app.core.database import get_session
from app.modules.risk.controls.access import Actor, principal
from ml.policy import authorize_reviewer

from .service import audit, bundle, enqueue, get_run

router = APIRouter(prefix="/api/v1/anomalies", tags=["anomaly recommendations"])
PRINCIPAL, SESSION = Depends(principal), Depends(get_session)


class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: UUID
    model_version_id: UUID
    invoice_ids: list[UUID] = Field(min_length=1, max_length=1000)
    explanations: bool = False


class ScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: UUID
    model_version_id: UUID
    invoice_id: UUID
    explanations: bool = True


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["dismissed", "needs_information", "escalated_for_investigation"]
    rationale: str = Field(min_length=1, max_length=2000)
    previous_review_id: UUID | None = None


def request_run(session: Any, actor: Any, body: Any, ids: Any) -> Any:
    try:
        run = enqueue(
            session, actor, body.dataset_id, body.model_version_id, ids, body.explanations
        )
    except PermissionError as exc:
        raise HTTPException(403, "Access denied") from exc
    except (ValueError, FileNotFoundError, ImportError) as exc:
        raise HTTPException(422, "Scoring context unavailable or invalid") from exc
    return {
        "id": str(run.id),
        "status": run.status,
        "notice": "Anomaly recommendation, never confirmed fraud",
    }


@router.post("/score", status_code=202)
def scoring(body: ScoreRequest, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    return request_run(session, actor, body, [body.invoice_id])


@router.post("/batch", status_code=202)
def batch(body: BatchRequest, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    return request_run(session, actor, body, body.invoice_ids)


def accessible_run(session: Any, actor: Any, run_id: Any) -> Any:
    try:
        return get_run(session, actor, run_id)
    except PermissionError as exc:
        raise HTTPException(404, "Run not found") from exc


@router.get("/runs/{run_id}")
def results(run_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    run = accessible_run(session, actor, run_id)
    payload = dict(run.result)
    payload.pop("explanations", None)
    reviews = session.scalars(
        select(models.AnomalyReview)
        .where(models.AnomalyReview.run_id == run_id)
        .distinct(models.AnomalyReview.invoice_id)
        .order_by(
            models.AnomalyReview.invoice_id,
            models.AnomalyReview.created_at.desc(),
            models.AnomalyReview.id.desc(),
        )
    ).all()
    latest: dict[str, str] = {}
    for review in reviews:
        latest.setdefault(str(review.invoice_id), review.decision)
    if run.status == "succeeded":
        payload["review_statuses"] = [
            latest.get(i, status)
            for i, status in zip(payload["invoice_ids"], payload["review_statuses"], strict=True)
        ]
    return {
        "id": str(run.id),
        "model_version_id": str(run.model_version_id),
        "status": run.status,
        "result": payload,
    }


@router.get("/runs/{run_id}/explanations")
def explanations(run_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    run = accessible_run(session, actor, run_id)
    if actor.role == "viewer":
        raise HTTPException(403, "Evidence access required")
    return {
        "status": run.status,
        "invoice_ids": run.result.get("invoice_ids", []),
        "explanations": run.result.get("explanations"),
        "notice": "Attribution is not causality or proof of fraud",
    }


@router.get("/models/{version_id}/evaluation")
def evaluation(version_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    if actor.role not in {"admin", "auditor"}:
        raise HTTPException(403, "Model evaluation access required")
    try:
        bundle(session, actor, version_id)
    except (PermissionError, ValueError, FileNotFoundError, ImportError) as exc:
        raise HTTPException(404, "Approved evaluation unavailable") from exc
    item = session.scalar(
        select(models.ModelEvaluation)
        .where(models.ModelEvaluation.model_version_id == version_id)
        .order_by(models.ModelEvaluation.evaluated_at.desc(), models.ModelEvaluation.id.desc())
        .limit(1)
    )
    if not item:
        raise HTTPException(404, "Evaluation not registered")
    return {
        "model_version_id": str(version_id),
        "dataset_id": str(item.dataset_id),
        "metrics": item.metrics,
        "status": str(item.status),
    }


@router.post("/runs/{run_id}/invoices/{invoice_id}/reviews", status_code=201)
def review(
    run_id: UUID,
    invoice_id: UUID,
    body: ReviewRequest,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    run = accessible_run(session, actor, run_id)
    try:
        authorize_reviewer(actor.role, actor.id, run.requested_by_id)
    except PermissionError as exc:
        raise HTTPException(403, "Independent auditor required") from exc
    ids = run.result.get("invoice_ids", [])
    if (
        run.status != "succeeded"
        or str(invoice_id) not in ids
        or not run.result["flagged"][ids.index(str(invoice_id))]
    ):
        raise HTTPException(404, "Flagged invoice not found")
    rationale = body.rationale.strip()
    if not rationale:
        raise HTTPException(422, "Review rationale required")
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"{run_id}:{invoice_id}"},
    )
    prior = session.scalar(
        select(models.AnomalyReview)
        .where(models.AnomalyReview.run_id == run_id, models.AnomalyReview.invoice_id == invoice_id)
        .order_by(models.AnomalyReview.created_at.desc(), models.AnomalyReview.id.desc())
        .limit(1)
    )
    if (prior.id if prior else None) != body.previous_review_id:
        raise HTTPException(409, "Review changed; reload latest decision")
    item = models.AnomalyReview(
        id=uuid4(),
        run_id=run_id,
        reviewer_id=actor.id,
        invoice_id=invoice_id,
        decision=body.decision,
        rationale=rationale,
        created_at=datetime.now(UTC),
    )
    session.add(item)
    audit(session, actor, run.dataset_id, "anomaly.review", item.id)
    session.commit()
    return {"id": str(item.id), "decision": item.decision}


@router.get("/runs/{run_id}/invoices/{invoice_id}/reviews")
def reviews(
    run_id: UUID, invoice_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    run = accessible_run(session, actor, run_id)
    if str(invoice_id) not in run.result.get("invoice_ids", []):
        raise HTTPException(404, "Invoice not found")
    return [
        {
            "id": str(r.id),
            "decision": r.decision,
            "rationale": r.rationale,
            "created_at": r.created_at,
        }
        for r in session.scalars(
            select(models.AnomalyReview)
            .where(
                models.AnomalyReview.run_id == run_id, models.AnomalyReview.invoice_id == invoice_id
            )
            .order_by(models.AnomalyReview.created_at.desc(), models.AnomalyReview.id.desc())
            .limit(100)
        )
    ]
