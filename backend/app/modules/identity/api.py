from datetime import UTC, datetime
from typing import Literal, TypedDict
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.modules.identity import service
from app.modules.identity.crypto import hash_password
from app.modules.identity.models import Department, Role, User, UserRole
from app.modules.identity.permissions import mask_email, permissions_for, retain_administrator
from app.modules.risk.controls.access import Actor, principal, resolve_actor

router = APIRouter(prefix="/api/v1", tags=["identity and access"])
SESSION = Depends(get_session)
ACTOR = Depends(principal)
COOKIE_PATH = "/api/v1/auth"


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: str = Field(min_length=3, max_length=320)
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def email_address(cls, value: str) -> str:
        import re

        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@\x00-\x1f]+@[^\s@\x00-\x1f]+\.[^\s@\x00-\x1f]+", value):
            raise ValueError("Valid email required")
        return value


class CreateUser(LoginRequest):
    display_name: str = Field(min_length=1, max_length=160, pattern=r"^[^\x00-\x1f]+$")
    role: Literal["admin", "analyst", "auditor", "viewer"]
    department_id: UUID | None = None


class UpdateUser(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    role: Literal["admin", "analyst", "auditor", "viewer"]
    department_id: UUID | None = None
    is_active: bool
    password: SecretStr | None = Field(default=None, min_length=15, max_length=128)


def origin(request: Request) -> None:
    # JSON plus exact Origin is required even at login (login CSRF).
    if request.headers.get("origin") not in request.app.state.settings.cors_origins:
        raise HTTPException(403, "Origin denied")
    if request.headers.get("content-type", "").split(";", 1)[0] != "application/json":
        raise HTTPException(415, "JSON required")


class TokenResponse(TypedDict):
    access_token: str
    token_type: str
    expires_in: int


def tokens(response: Response, request: Request, result: service.TokenResult) -> TokenResponse:
    access, refresh, csrf, expires = result
    secure = request.app.state.settings.environment == "production"
    lifetime = max(0, int((expires - datetime.now(UTC)).total_seconds()))
    for name, value, httponly in (
        ("risklens_refresh", refresh, True),
        ("risklens_csrf", csrf, False),
    ):
        response.set_cookie(
            name,
            value,
            max_age=lifetime,
            httponly=httponly,
            secure=secure,
            samesite="strict",
            path=COOKIE_PATH if httponly else "/",
        )
    response.headers["Cache-Control"] = "no-store"
    return {
        "access_token": access,
        "token_type": "bearer",
        "expires_in": request.app.state.settings.access_token_minutes * 60,
    }


@router.post("/auth/login")
def login(
    body: LoginRequest, request: Request, response: Response, session: Session = SESSION
) -> TokenResponse:
    origin(request)
    return tokens(
        response,
        request,
        service.login(session, request, body.email, body.password.get_secret_value()),
    )


@router.post("/auth/refresh")
def refresh(request: Request, response: Response, session: Session = SESSION) -> TokenResponse:
    origin(request)
    return tokens(response, request, service.refresh(session, request))


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response, session: Session = SESSION) -> None:
    origin(request)
    family, _ = service.cookie_family(session, request)
    family.revoked_at = datetime.now(UTC)
    service.audit(
        session, request, "auth.logout", family.id, resolve_actor(session, family.user_id)
    )
    session.commit()
    for name in ("risklens_refresh", "risklens_csrf"):
        response.delete_cookie(
            name,
            path=COOKIE_PATH if name == "risklens_refresh" else "/",
            secure=request.app.state.settings.environment == "production",
            httponly=name == "risklens_refresh",
            samesite="strict",
        )
    response.headers["Cache-Control"] = "no-store"


@router.get("/auth/me")
def me(
    actor: Actor = ACTOR, session: Session = SESSION
) -> dict[str, UUID | str | bool | list[str] | None]:
    user = session.get(User, actor.id)
    if user is None or not user.is_active:
        raise HTTPException(401, "Active account required")
    department = session.get(Department, actor.department_id) if actor.department_id else None
    return {
        "id": actor.id,
        "role": actor.role,
        "display_name": user.display_name,
        "department_id": actor.department_id,
        "department_name": department.name if department else None,
        "is_demo": user.is_demo,
        "permissions": permissions_for(actor.role),
    }


def membership(session: Session, role: str, department_id: UUID | None) -> Role:
    if role != "admin" and department_id is None:
        raise HTTPException(422, "Non-administrators require a department")
    if department_id is not None:
        department = session.get(Department, department_id)
        if department is None or not department.is_active:
            raise HTTPException(422, "Active department required")
    row = session.scalar(select(Role).where(Role.code == role))
    if row is None:
        raise HTTPException(503, "Role catalogue unavailable")
    return row


@router.get("/users")
def users(
    actor: Actor = ACTOR,
    session: Session = SESSION,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1000000),
) -> list[dict[str, UUID | str | bool | None]]:
    rows = session.execute(
        select(User, Role.code)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .order_by(User.created_at, User.id)
        .limit(limit)
        .offset(offset)
    )
    return [
        {
            "id": u.id,
            "email_masked": mask_email(u.email),
            "display_name": u.display_name,
            "is_active": u.is_active,
            "is_demo": u.is_demo,
            "department_id": u.department_id,
        }
        | {"role": str(role)}
        for u, role in rows
    ]


@router.post("/users", status_code=201)
def create_user(
    body: CreateUser, request: Request, actor: Actor = ACTOR, session: Session = SESSION
) -> dict[str, UUID]:
    try:
        encoded = hash_password(body.password.get_secret_value())
    except ValueError as exc:
        raise HTTPException(422, "Password policy not met") from exc
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": "identity-admin"}
    )
    session.expire_all()
    actor = principal(request, session)
    role = membership(session, body.role, body.department_id)
    user = User(
        id=uuid4(),
        email=body.email,
        display_name=body.display_name,
        department_id=body.department_id,
        password_hash=encoded,
        is_active=True,
        is_demo=False,
    )
    try:
        session.add(user)
        session.flush()
        session.add(UserRole(user_id=user.id, role_id=role.id, granted_by_id=actor.id))
        service.audit(
            session,
            request,
            "identity.created",
            user.id,
            actor,
            metadata={
                "role": body.role,
                "department_id": str(body.department_id) if body.department_id else None,
            },
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, "Identity cannot be created") from exc
    return {"id": user.id}


@router.put("/users/{user_id}")
def update_user(
    user_id: UUID,
    body: UpdateUser,
    request: Request,
    actor: Actor = ACTOR,
    session: Session = SESSION,
) -> dict[str, UUID | str | bool]:
    # Serialize administrators to protect the final active administrator from concurrent demotions.
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": "identity-admin"}
    )
    session.expire_all()
    actor = principal(request, session)
    user = session.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(404, "Identity unavailable")
    assignment = session.scalar(
        select(UserRole).where(UserRole.user_id == user.id).with_for_update()
    )
    if assignment is None:
        raise HTTPException(409, "Identity has no role assignment")
    role = membership(session, body.role, body.department_id)
    old_role = session.get(Role, assignment.role_id)
    if old_role is None:
        raise HTTPException(409, "Role catalogue unavailable")
    if old_role.code == "admin" and user.is_active and (body.role != "admin" or not body.is_active):
        others = session.scalar(
            select(User.id)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                Role.code == "admin",
                User.is_active.is_(True),
                User.is_demo.is_(False),
                User.id != user.id,
            )
            .limit(1)
        )
        try:
            retain_administrator(
                str(old_role.code), user.is_active, body.role, body.is_active, others is not None
            )
        except ValueError as exc:
            raise HTTPException(409, "Retain an active administrator") from exc
    before = {
        "role": str(old_role.code),
        "is_active": user.is_active,
        "department_id": str(user.department_id) if user.department_id else None,
    }
    if body.password:
        try:
            user.password_hash = hash_password(body.password.get_secret_value())
        except ValueError as exc:
            raise HTTPException(422, "Password policy not met") from exc
    user.is_active, user.department_id = body.is_active, body.department_id
    assignment.role_id, assignment.granted_by_id = role.id, actor.id
    service.revoke_user(session, user.id)
    service.audit(
        session,
        request,
        "identity.updated_sessions_revoked",
        user.id,
        actor,
        metadata={
            "before": before,
            "after": {
                "role": body.role,
                "is_active": body.is_active,
                "department_id": str(body.department_id) if body.department_id else None,
            },
            "password_reset": body.password is not None,
        },
    )
    session.commit()
    return {"id": user.id, "is_active": user.is_active, "role": body.role}
