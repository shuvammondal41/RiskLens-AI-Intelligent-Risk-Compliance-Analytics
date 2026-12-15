"""Shared departmental risk reporting queries for the register and scoped exports."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app import models
from app.modules.risk.controls.access import Actor
from app.modules.risk.erm import analytics


def scoped_query(actor: Actor, dataset_id: UUID) -> Select[tuple[models.RiskRegister]]:
    query = select(models.RiskRegister).where(models.RiskRegister.dataset_id == dataset_id)
    if actor.department_id:
        query = query.where(models.RiskRegister.department_id == actor.department_id)
    return query


def analytics_data(
    session: Session, actor: Actor, dataset_id: UUID, as_of: datetime
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    if as_of.tzinfo is None or as_of > datetime.now(UTC):
        raise HTTPException(422, "Explicit timezone and nonfuture as-of required")
    ids = list(
        session.scalars(
            scoped_query(actor, dataset_id).with_only_columns(models.RiskRegister.id).limit(5001)
        )
    )
    if len(ids) > 5000:
        raise HTTPException(422, "Analytics bound exceeds 5000 risks; narrow the dataset")
    events = session.scalars(
        select(models.RiskChangeEvent)
        .where(models.RiskChangeEvent.risk_id.in_(ids), models.RiskChangeEvent.created_at <= as_of)
        .order_by(models.RiskChangeEvent.created_at, models.RiskChangeEvent.version)
        .limit(100001)
    ).all()
    history = session.scalars(
        select(models.RiskAssessment)
        .where(models.RiskAssessment.risk_id.in_(ids), models.RiskAssessment.assessed_at <= as_of)
        .order_by(models.RiskAssessment.assessed_at, models.RiskAssessment.id)
        .limit(100001)
    ).all()
    if len(events) > 100000 or len(history) > 100000:
        raise HTTPException(422, "Analytics history bound exceeded")
    documented = {e.risk_id for e in events}
    legacy = (
        session.scalar(
            select(func.count())
            .select_from(models.RiskRegister)
            .where(
                models.RiskRegister.id.in_(ids),
                models.RiskRegister.created_at <= as_of,
                ~models.RiskRegister.id.in_(documented),
            )
        )
        or 0
    )
    return (
        [
            {
                "risk_id": str(e.risk_id),
                "at": e.created_at,
                "version": e.version,
                "state": e.after_state,
            }
            for e in events
        ],
        [
            {
                "id": str(a.id),
                "risk_id": str(a.risk_id),
                "at": a.assessed_at,
                "score": a.details["score"] if a.details else None,
            }
            for a in history
        ],
        legacy,
    )


def trend_report(
    session: Session, actor: Actor, dataset_id: UUID, start: datetime, end: datetime
) -> dict[str, Any]:
    events, history, legacy = analytics_data(session, actor, dataset_id, end)
    try:
        return {
            "legacy_without_history_at_end": legacy,
            "months": analytics.trends(events, history, start, end),
        }
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
