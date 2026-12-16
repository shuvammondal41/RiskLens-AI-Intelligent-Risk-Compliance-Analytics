"""Authenticated model inventory and version-specific governance HTTP contracts."""

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.core.database import get_session
from app.modules.risk.controls.access import Actor, principal

from . import service

router = APIRouter(prefix="/api/v1/model-governance", tags=["AI model governance"])
PRINCIPAL, SESSION = Depends(principal), Depends(get_session)
LIMIT = Query(50, ge=1, le=200)
OFFSET = Query(0, ge=0)


class Card(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    intended_use: str = Field(min_length=1, max_length=4000)
    business_context: str = Field(min_length=1, max_length=4000)
    stakeholders: str = Field(min_length=1, max_length=4000)
    potential_harms: str = Field(min_length=1, max_length=4000)
    limitations: str = Field(min_length=1, max_length=4000)
    human_oversight: str = Field(min_length=1, max_length=4000)
    explainability: str = Field(min_length=1, max_length=4000)
    data_quality: str = Field(min_length=1, max_length=4000)
    mitigation_strategy: str = Field(min_length=1, max_length=4000)
    training_date: date


class Enrollment(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    owner_id: UUID
    card: Card
    policy: dict[str, Any] = Field(default_factory=dict)
    rationale: str = Field(min_length=1, max_length=2000)


class Edit(Enrollment):
    revision: int = Field(ge=1)


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    revision: int = Field(ge=1)
    action: Literal["submit", "resubmit", "approve", "return", "review_due", "deprecate", "retire"]
    rationale: str = Field(min_length=1, max_length=2000)
    evaluation_id: UUID | None = None
    drift_id: UUID | None = None


class DriftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=1)
    observed_dataset_id: UUID
    baseline_start: date
    baseline_end: date
    observed_start: date
    observed_end: date


class IssueRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    revision: int = Field(ge=1)
    kind: Literal["risk", "incident"]
    severity: Literal["low", "moderate", "high", "critical"]
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=4000)
    mitigation: str = Field(min_length=1, max_length=4000)
    success_criteria: str = Field(min_length=1, max_length=2000)
    owner_id: UUID
    due_date: date


class IssueAction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    revision: int = Field(ge=1)
    action: Literal["mitigate", "resolve", "accept"]
    evidence: str = Field(min_length=1, max_length=4000)


def mutation(session: Session, operation: Callable[[], Any]) -> Any:
    try:
        result = operation()
        session.commit()
        return result
    except PermissionError as exc:
        session.rollback()
        raise HTTPException(403, "Governance action denied") from exc
    except ValueError as exc:
        session.rollback()
        raise HTTPException(422, str(exc)) from exc
    except Exception:
        session.rollback()
        raise


def serialize(row: models.ModelGovernance) -> dict[str, Any]:
    today = datetime.now(UTC).date()
    return {
        "id": str(row.id),
        "model_version_id": str(row.model_version_id),
        "owner_id": str(row.owner_id),
        "department_id": str(row.department_id),
        "state": row.state,
        "revision": row.revision,
        "card": row.card,
        "policy": row.policy,
        "next_review": row.next_review,
        "overdue": bool(row.next_review and row.next_review <= today),
        "approved_digest": row.approved_digest,
        "advisory_only": True,
        "certification": "none",
    }


@router.get("/models")
def inventory(
    actor: Actor = PRINCIPAL, session: Session = SESSION, limit: int = LIMIT, offset: int = OFFSET
) -> dict[str, Any]:
    query = (
        select(
            models.ModelVersion,
            models.ModelRegistry,
            models.ModelGovernance.owner_id,
            models.ModelGovernance.state,
        )
        .join(models.ModelRegistry, models.ModelVersion.model_id == models.ModelRegistry.id)
        .outerjoin(
            models.ModelGovernance,
            models.ModelGovernance.model_version_id == models.ModelVersion.id,
        )
    )
    if actor.role != "admin":
        query = query.where(
            models.ModelVersion.feature_schema["department_ids"] == [str(actor.department_id)],
            ~service.conflicting_enrollment(actor),
        )
    records = session.execute(
        query.order_by(
            models.ModelRegistry.name, models.ModelVersion.version, models.ModelVersion.id
        )
        .offset(offset)
        .limit(limit + 1)
    ).all()
    items = []
    for item, registry, owner_id, state in records[:limit]:
        items.append(
            {
                "model_id": str(registry.id),
                "model_name": registry.name,
                "version_id": str(item.id),
                "version": item.version,
                "algorithm": item.feature_schema.get("algorithm"),
                "training_dataset_id": str(item.training_dataset_id),
                "owner_id": str(owner_id) if owner_id else None,
                "governance_state": state or "not_enrolled",
                "legacy_status": str(item.status),
            }
        )
    return {"items": items, "limit": limit, "offset": offset, "has_more": len(records) > limit}


@router.get("/models/{model_id}/versions")
def versions(
    model_id: UUID,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
    limit: int = LIMIT,
    offset: int = OFFSET,
) -> dict[str, Any]:
    query = select(models.ModelVersion).where(models.ModelVersion.model_id == model_id)
    if actor.role != "admin":
        query = query.where(
            models.ModelVersion.feature_schema["department_ids"] == [str(actor.department_id)],
            ~service.conflicting_enrollment(actor),
        )
    rows = session.scalars(
        query.order_by(models.ModelVersion.version, models.ModelVersion.id)
        .offset(offset)
        .limit(limit + 1)
    ).all()
    return {
        "items": [
            {
                "id": str(r.id),
                "version": r.version,
                "artifact_checksum": r.artifact_checksum,
                "training_dataset_id": str(r.training_dataset_id),
                "algorithm": r.feature_schema.get("algorithm"),
                "mlflow_run_id": r.mlflow_run_id,
            }
            for r in rows[:limit]
        ],
        "limit": limit,
        "offset": offset,
        "has_more": len(rows) > limit,
    }


@router.post("/versions/{version_id}/enrollment", status_code=201)
def enroll(
    version_id: UUID, body: Enrollment, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    row = mutation(
        session,
        lambda: service.enroll(
            session,
            actor,
            version_id,
            body.owner_id,
            body.card.model_dump(mode="json"),
            body.policy,
            body.rationale,
        ),
    )
    return serialize(row)


@router.get("/versions/{version_id}/card")
def card(version_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    item, row = service.profile(session, actor, version_id)
    registry = session.get(models.ModelRegistry, item.model_id)
    dataset = session.get(models.DatasetGenerationRun, item.training_dataset_id)
    return serialize(row) | {
        "model_name": registry.name if registry else None,
        "version": item.version,
        "algorithm": item.feature_schema.get("algorithm"),
        "mlflow_run_id": item.mlflow_run_id,
        "training_date_provenance": "owner_attested",
        "dataset_version": {
            "id": str(item.training_dataset_id),
            "generator_version": dataset.generator_version if dataset else None,
            "config_hash": dataset.config_hash if dataset else None,
            "output_checksum": dataset.output_checksum if dataset else None,
        },
        "evaluation_history_url": f"/api/v1/model-governance/versions/{item.id}/evaluations",
    }


@router.put("/versions/{version_id}/card")
def edit(version_id: UUID, body: Edit, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    return serialize(
        mutation(
            session,
            lambda: service.edit(
                session,
                actor,
                version_id,
                body.revision,
                body.owner_id,
                body.card.model_dump(mode="json"),
                body.policy,
                body.rationale,
            ),
        )
    )


@router.post("/versions/{version_id}/actions")
def action(
    version_id: UUID, body: Action, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    return serialize(
        mutation(
            session,
            lambda: service.act(
                session,
                actor,
                version_id,
                body.revision,
                body.action,
                body.rationale,
                body.evaluation_id,
                body.drift_id,
            ),
        )
    )


@router.get("/versions/{version_id}/evaluations")
def evaluations(
    version_id: UUID,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
    limit: int = LIMIT,
    offset: int = OFFSET,
) -> Any:
    service.version(session, actor, version_id)
    rows = session.scalars(
        select(models.ModelEvaluation)
        .where(models.ModelEvaluation.model_version_id == version_id)
        .order_by(models.ModelEvaluation.evaluated_at.desc(), models.ModelEvaluation.id)
        .offset(offset)
        .limit(limit + 1)
    ).all()
    return {
        "items": [
            {
                "id": str(r.id),
                "dataset_id": str(r.dataset_id),
                "evaluated_at": r.evaluated_at,
                "status": str(r.status),
                "metrics": r.metrics,
            }
            for r in rows[:limit]
        ],
        "limit": limit,
        "offset": offset,
        "has_more": len(rows) > limit,
    }


@router.get("/versions/{version_id}/drift")
def drift_reports(
    version_id: UUID,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
    limit: int = LIMIT,
    offset: int = OFFSET,
) -> Any:
    service.profile(session, actor, version_id)
    rows = session.scalars(
        select(models.DriftReport)
        .where(models.DriftReport.model_version_id == version_id)
        .order_by(models.DriftReport.reported_at.desc(), models.DriftReport.id)
        .offset(offset)
        .limit(limit + 1)
    ).all()
    return {
        "items": [
            {
                "id": str(r.id),
                "baseline_dataset_id": str(r.baseline_dataset_id),
                "observed_dataset_id": str(r.observed_dataset_id),
                "reported_at": r.reported_at,
                "status": str(r.status),
                "metrics": r.metrics,
            }
            for r in rows[:limit]
        ],
        "limit": limit,
        "offset": offset,
        "has_more": len(rows) > limit,
    }


@router.post("/versions/{version_id}/drift", status_code=201)
def monitor(
    version_id: UUID, body: DriftRequest, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    r = mutation(session, lambda: service.drift(session, actor, version_id, **body.model_dump()))
    return {
        "id": str(r.id),
        "metrics": r.metrics,
        "status": str(r.status),
        "reload_governance_revision": True,
    }


@router.get("/versions/{version_id}/approvals")
def approvals(
    version_id: UUID,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
    limit: int = LIMIT,
    offset: int = OFFSET,
) -> Any:
    _, row = service.profile(session, actor, version_id)
    rows = session.scalars(
        select(models.ModelGovernanceEvent)
        .where(models.ModelGovernanceEvent.governance_id == row.id)
        .order_by(models.ModelGovernanceEvent.revision.desc())
        .offset(offset)
        .limit(limit + 1)
    ).all()
    return {
        "items": [
            {
                "id": str(r.id),
                "revision": r.revision,
                "action": r.action,
                "actor_id": str(r.actor_id),
                "rationale": r.rationale,
                "snapshot": r.snapshot,
                "created_at": r.created_at,
            }
            for r in rows[:limit]
        ],
        "limit": limit,
        "offset": offset,
        "has_more": len(rows) > limit,
    }


@router.get("/versions/{version_id}/risks")
def issues(
    version_id: UUID,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
    limit: int = LIMIT,
    offset: int = OFFSET,
) -> Any:
    _, row = service.profile(session, actor, version_id)
    rows = session.scalars(
        select(models.ModelIssue)
        .where(models.ModelIssue.governance_id == row.id)
        .order_by(models.ModelIssue.created_at.desc(), models.ModelIssue.id)
        .offset(offset)
        .limit(limit + 1)
    ).all()
    return {
        "items": [
            {
                "id": str(r.id),
                "kind": r.kind,
                "severity": r.severity,
                "title": r.title,
                "status": r.status,
                "details": r.details,
                "owner_id": str(r.owner_id),
                "due_date": r.due_date,
                "overdue": r.due_date < datetime.now(UTC).date()
                and r.status in {"open", "mitigating"},
            }
            for r in rows[:limit]
        ],
        "limit": limit,
        "offset": offset,
        "has_more": len(rows) > limit,
    }


@router.post("/versions/{version_id}/risks", status_code=201)
def open_issue(
    version_id: UUID, body: IssueRequest, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    data = body.model_dump(exclude={"revision", "description", "mitigation", "success_criteria"})
    data["details"] = body.model_dump(include={"description", "mitigation", "success_criteria"})
    r = mutation(
        session, lambda: service.open_issue(session, actor, version_id, body.revision, data)
    )
    return {"id": str(r.id), "status": r.status, "reload_governance_revision": True}


@router.post("/versions/{version_id}/risks/{issue_id}/actions")
def issue_action(
    version_id: UUID,
    issue_id: UUID,
    body: IssueAction,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    r = mutation(
        session,
        lambda: service.issue_action(
            session, actor, version_id, body.revision, issue_id, body.action, body.evidence
        ),
    )
    return {"id": str(r.id), "status": r.status, "reload_governance_revision": True}
