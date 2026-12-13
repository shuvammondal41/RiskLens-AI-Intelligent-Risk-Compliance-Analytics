from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal, NoReturn
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.core.database import get_session
from app.modules.risk.controls.access import Actor, principal
from app.modules.risk.erm import analytics, service
from app.modules.risk.erm.domain import Policy, evidence_target, score

router = APIRouter(prefix="/api/v1", tags=["enterprise risk"])
PRINCIPAL, SESSION = Depends(principal), Depends(get_session)
Level = Annotated[StrictInt, Field(ge=1, le=5)]
Text = Annotated[str, Field(min_length=1, max_length=4000, pattern=r"\S")]
DecimalInput = Annotated[str, Field(min_length=1, max_length=24)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PolicyRequest(Body):
    configuration: dict[str, Any]

    @model_validator(mode="after")
    def valid_policy(self) -> "PolicyRequest":
        try:
            self.configuration = Policy(**self.configuration).document()
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid risk policy configuration") from exc
        return self


class RiskProfile(Body):
    title: str = Field(min_length=1, max_length=200, pattern=r"\S")
    description: Text
    category: str = Field(min_length=1, max_length=40)
    business_process: str = Field(min_length=1, max_length=160, pattern=r"\S")
    owner_id: UUID
    root_cause: Text
    mitigation_strategy: str = Field(max_length=4000)
    review_date: date
    policy_id: UUID
    appetite_limit: DecimalInput | None = None


class CreateRequest(RiskProfile):
    dataset_id: UUID
    department_id: UUID
    code: str = Field(min_length=1, max_length=40, pattern=r"^[A-Z0-9][A-Z0-9_-]*$")
    rationale: Text


class EditRequest(RiskProfile):
    version: int = Field(ge=1, strict=True)
    rationale: Text


class ScoreRequest(Body):
    likelihood: Level
    financial_impact: Level
    operational_impact: Level
    effectiveness: DecimalInput
    exposure_amount: DecimalInput | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")


class PreviewRequest(ScoreRequest):
    policy_id: UUID
    category: str = Field(min_length=1, max_length=40)
    appetite: DecimalInput | None = None


class AssessmentRequest(ScoreRequest):
    version: int = Field(ge=1, strict=True)
    rationale: Text


class ActionRequest(Body):
    version: int = Field(ge=1, strict=True)
    action: Literal["review", "accept", "escalate", "mitigate", "close", "reopen"]
    rationale: Text


class ControlRequest(Body):
    version: int = Field(ge=1, strict=True)
    control_definition_id: UUID
    rationale: Text


class EvidenceRequest(Body):
    version: int = Field(ge=1, strict=True)
    kind: Literal["note", "control", "anomaly", "audit"]
    description: Text
    violation_id: UUID | None = None
    evidence_id: UUID | None = None
    anomaly_run_id: UUID | None = None
    invoice_id: UUID | None = None

    @model_validator(mode="after")
    def target(self) -> "EvidenceRequest":
        present = {
            key
            for key in ("violation_id", "evidence_id", "anomaly_run_id", "invoice_id")
            if getattr(self, key) is not None
        }
        evidence_target(self.kind, present)
        return self


def request_id(request: Request) -> UUID:
    return UUID(request.state.request_id)


def failure(session: Session, exc: Exception) -> NoReturn:
    session.rollback()
    if isinstance(exc, PermissionError):
        raise HTTPException(403, "Risk operation not permitted") from exc
    if isinstance(exc, IntegrityError):
        raise HTTPException(409, "Duplicate or inconsistent risk record") from exc
    raise HTTPException(422, str(exc)) from exc


@router.get("/risk-policies/template")
def template(actor: Actor = PRINCIPAL) -> Any:
    return {"illustrative_only": True, "configuration": Policy().document()}


@router.post("/risk-policies", status_code=201)
def create_policy(
    body: PolicyRequest, request: Request, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    if actor.role != "admin":
        raise HTTPException(403, "Only admin may version illustrative policies")
    session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('risk-policy', 0))"))
    version = (session.scalar(select(func.max(models.RiskPolicy.version))) or 0) + 1
    row = models.RiskPolicy(
        id=uuid4(), version=version, created_by_id=actor.id, configuration=body.configuration
    )
    session.add(row)
    session.add(
        models.AuditLog(
            actor_id=actor.id,
            actor_role=actor.role,
            dataset_id=None,
            action="risk.policy_create",
            object_type="risk_policy",
            object_id=row.id,
            request_id=request_id(request),
            outcome="success",
            safe_metadata={"version": version},
        )
    )
    session.commit()
    return {"id": str(row.id), "version": version, "configuration": row.configuration}


@router.get("/risk-policies")
def policies(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    return [
        {"id": str(r.id), "version": r.version, "configuration": r.configuration}
        for r in session.scalars(
            select(models.RiskPolicy)
            .order_by(models.RiskPolicy.version.desc())
            .offset(offset)
            .limit(limit)
        )
    ]


@router.get("/risk-categories")
def categories(policy_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    row, config = service.policy(session, policy_id)
    return {
        "policy_id": str(row.id),
        "policy_version": row.version,
        "categories": config.categories,
    }


@router.post("/risks/score")
def preview(body: PreviewRequest, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    _, config = service.policy(session, body.policy_id)
    try:
        return {
            "preview_only": True,
            "score": score(config, **body.model_dump(exclude={"policy_id"})),
        }
    except ValueError as exc:
        failure(session, exc)


@router.post("/risks", status_code=201)
def create(
    body: CreateRequest, request: Request, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    try:
        risk = service.create(
            session,
            actor,
            body.model_dump(exclude={"rationale"}),
            body.rationale,
            request_id(request),
        )
        return service.state(risk)
    except (ValueError, PermissionError, IntegrityError) as exc:
        failure(session, exc)


def scoped_query(actor: Actor, dataset_id: UUID) -> Any:
    query = select(models.RiskRegister).where(models.RiskRegister.dataset_id == dataset_id)
    if actor.department_id:
        query = query.where(models.RiskRegister.department_id == actor.department_id)
    return query


@router.get("/risks")
def risks(
    dataset_id: UUID,
    status: Literal["open", "mitigating", "accepted", "closed"] | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    query = scoped_query(actor, dataset_id)
    if status:
        query = query.where(models.RiskRegister.status == status)
    return [
        service.state(r)
        for r in session.scalars(
            query.order_by(models.RiskRegister.code, models.RiskRegister.id)
            .offset(offset)
            .limit(limit)
        )
    ]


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


@router.get("/risks/heatmap")
def heatmap(
    dataset_id: UUID, as_of: datetime, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Any:
    events, history, legacy = analytics_data(session, actor, dataset_id, as_of)
    result = analytics.heatmap(analytics.portfolio(events, history, as_of))
    return {"as_of": as_of, "legacy_without_history": legacy, **result}


@router.get("/risks/trends")
def trends(
    dataset_id: UUID,
    start: datetime,
    end: datetime,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    events, history, legacy = analytics_data(session, actor, dataset_id, end)
    try:
        return {
            "legacy_without_history_at_end": legacy,
            "months": analytics.trends(events, history, start, end),
        }
    except ValueError as exc:
        failure(session, exc)


@router.get("/risks/{risk_id}")
def detail(risk_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    risk = service.get_risk(session, actor, risk_id)
    ctx, latest = service.context(session, actor, risk)
    return {
        **service.state(risk),
        "assessment": {
            "id": str(latest.id),
            "assessed_at": latest.assessed_at,
            "details": latest.details,
        }
        if latest
        else None,
        "reviewed": ctx.reviewed,
    }


@router.put("/risks/{risk_id}")
def edit(
    risk_id: UUID,
    body: EditRequest,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    risk = service.get_risk(session, actor, risk_id, body.version)
    try:
        service.edit(
            session,
            actor,
            risk,
            body.model_dump(exclude={"version", "rationale"}),
            body.rationale,
            request_id(request),
        )
        return service.state(risk)
    except (ValueError, PermissionError, IntegrityError) as exc:
        failure(session, exc)


@router.post("/risks/{risk_id}/assessments", status_code=201)
def assess(
    risk_id: UUID,
    body: AssessmentRequest,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    risk = service.get_risk(session, actor, risk_id, body.version)
    try:
        row = service.assess(
            session,
            actor,
            risk,
            body.model_dump(exclude={"version", "rationale"}),
            body.rationale,
            request_id(request),
        )
        return {"id": str(row.id), "risk_version": risk.lock_version, "details": row.details}
    except (ValueError, PermissionError, IntegrityError) as exc:
        failure(session, exc)


@router.get("/risks/{risk_id}/assessments")
def assessments(
    risk_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    service.get_risk(session, actor, risk_id)
    return [
        {
            "id": str(a.id),
            "assessed_at": a.assessed_at,
            "assessed_by_id": str(a.assessed_by_id),
            "rationale": a.rationale,
            "details": a.details,
            "legacy_unscored": a.details is None,
        }
        for a in session.scalars(
            select(models.RiskAssessment)
            .where(models.RiskAssessment.risk_id == risk_id)
            .order_by(models.RiskAssessment.assessed_at.desc(), models.RiskAssessment.id.desc())
            .offset(offset)
            .limit(limit)
        )
    ]


@router.post("/risks/{risk_id}/actions")
def action(
    risk_id: UUID,
    body: ActionRequest,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    risk = service.get_risk(session, actor, risk_id, body.version)
    try:
        service.act(session, actor, risk, body.action, body.rationale, request_id(request))
        return service.state(risk)
    except (ValueError, PermissionError, IntegrityError) as exc:
        failure(session, exc)


@router.post("/risks/{risk_id}/controls", status_code=201)
def link_control(
    risk_id: UUID,
    body: ControlRequest,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    risk = service.get_risk(session, actor, risk_id, body.version)
    try:
        return {
            "id": str(
                service.link_control(
                    session,
                    actor,
                    risk,
                    body.control_definition_id,
                    body.rationale,
                    request_id(request),
                )
            ),
            "risk_version": risk.lock_version,
        }
    except (ValueError, PermissionError, IntegrityError) as exc:
        failure(session, exc)


@router.get("/risks/{risk_id}/controls")
def controls(risk_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION) -> Any:
    service.get_risk(session, actor, risk_id)
    return [
        {
            "id": str(m.id),
            "control_definition_id": str(m.control_definition_id),
            "rationale": m.rationale,
        }
        for m in session.scalars(
            select(models.RiskControlMapping)
            .where(models.RiskControlMapping.risk_id == risk_id)
            .order_by(models.RiskControlMapping.control_definition_id)
            .limit(100)
        )
    ]


@router.post("/risks/{risk_id}/evidence", status_code=201)
def link_evidence(
    risk_id: UUID,
    body: EvidenceRequest,
    request: Request,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    risk = service.get_risk(session, actor, risk_id, body.version)
    try:
        return {
            "id": str(
                service.link_evidence(
                    session, actor, risk, body.model_dump(exclude={"version"}), request_id(request)
                )
            ),
            "risk_version": risk.lock_version,
        }
    except (ValueError, PermissionError, IntegrityError) as exc:
        failure(session, exc)


@router.get("/risks/{risk_id}/evidence")
def evidence(
    risk_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    service.get_risk(session, actor, risk_id)
    if actor.role == "viewer":
        raise HTTPException(403, "Evidence access required")
    return [
        {
            "id": str(e.id),
            "kind": e.kind,
            "snapshot": e.snapshot,
            "checksum": e.checksum,
            "created_at": e.created_at,
        }
        for e in session.scalars(
            select(models.RiskEvidenceLink)
            .where(models.RiskEvidenceLink.risk_id == risk_id)
            .order_by(models.RiskEvidenceLink.created_at.desc(), models.RiskEvidenceLink.id.desc())
            .offset(offset)
            .limit(limit)
        )
    ]


@router.get("/risks/{risk_id}/history")
def history(
    risk_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Any:
    service.get_risk(session, actor, risk_id)
    return [
        {
            "id": str(e.id),
            "action": e.action,
            "actor_id": str(e.actor_id),
            "version": e.version,
            "at": e.created_at,
            "rationale": e.rationale,
            "before": e.before_state,
            "after": e.after_state,
            "assessment_id": str(e.assessment_id) if e.assessment_id else None,
        }
        for e in session.scalars(
            select(models.RiskChangeEvent)
            .where(models.RiskChangeEvent.risk_id == risk_id)
            .order_by(models.RiskChangeEvent.version.desc())
            .offset(offset)
            .limit(limit)
        )
    ]
