from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.modules.identity.models import Role, User, UserRole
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
    return Actor(user.id, str(role), user.department_id if role != "admin" else None)


SESSION = Depends(get_session)


def principal(request: Request, session: Session = SESSION) -> Actor:
    # Only trusted authentication middleware may set this state; no user/role request headers.
    user_id = getattr(request.state, "authenticated_user_id", None)
    if user_id is None:
        raise HTTPException(401, "Authentication required; identity integration is not configured")
    try:
        return resolve_actor(session, UUID(str(user_id)))
    except (ValueError, PermissionError) as exc:
        raise HTTPException(403, "Access denied") from exc


def allowed_run(actor: Actor, job: ControlExecutionRun) -> None:
    if actor.department_id and job.parameters["scope"]["department_id"] != str(actor.department_id):
        raise PermissionError("Run outside department scope")


def can_review(actor: Actor, job: ControlExecutionRun) -> None:
    allowed_run(actor, job)
    if actor.role != "auditor" or actor.id == job.requested_by_id:
        raise PermissionError("Independent auditor required")
