from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.modules.identity.models import Department, Role, User, UserRole
from app.modules.risk.models import ControlExecutionRun


@dataclass(frozen=True)
class Actor:
    id: UUID
    role: str
    department_id: UUID | None


def resolve_actor(session: Session, user_id: UUID) -> Actor:
    user = session.get(User, user_id)
    role = session.scalar(
        select(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    )
    if not user or not user.is_active or role is None:
        raise PermissionError("Active assigned identity required")
    if role != "admin" and user.department_id is None:
        raise PermissionError("Department scope required")
    if role != "admin" and user.department_id is not None:
        department = session.get(Department, user.department_id)
        if department is None or not department.is_active:
            raise PermissionError("Active department required")
    return Actor(user.id, str(role), user.department_id if role != "admin" else None)


SESSION = Depends(get_session)
BEARER = Security(HTTPBearer(auto_error=False, bearerFormat="JWT"))


def principal(
    request: Request,
    session: Session = SESSION,
    _credentials: HTTPAuthorizationCredentials | None = BEARER,
) -> Actor:
    # HTTPBearer describes OpenAPI; direct header validation also supports post-stream rechecks.
    from app.modules.identity.permissions import authorize_route
    from app.modules.identity.service import audit, authenticated_session

    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token or " " in token:
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
    family = authenticated_session(session, request, token)
    try:
        actor = resolve_actor(session, family.user_id)
        request.state.actor_id, request.state.actor_role = str(actor.id), actor.role
        try:
            authorize_route(actor.role, request.method, request.scope["route"].path)
        except PermissionError:
            audit(
                session,
                request,
                "access.denied",
                None,
                actor,
                "denied",
                {"method": request.method, "route": request.scope["route"].path},
            )
            session.commit()
            raise
        return actor
    except PermissionError as exc:
        raise HTTPException(403, "Access denied") from exc


def allowed_run(actor: Actor, job: ControlExecutionRun) -> None:
    from app.modules.identity.permissions import same_department

    same_department(
        str(actor.department_id) if actor.department_id else None,
        job.parameters["scope"]["department_id"],
    )


def can_review(actor: Actor, job: ControlExecutionRun) -> None:
    allowed_run(actor, job)
    if actor.role != "auditor" or actor.id == job.requested_by_id:
        raise PermissionError("Independent auditor required")
