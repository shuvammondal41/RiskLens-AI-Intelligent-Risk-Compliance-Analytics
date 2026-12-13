"""Session lifecycle and atomic security events. Raw refresh tokens never reach SQL."""

import secrets
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from fastapi import HTTPException, Request
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.modules.identity.crypto import (
    DUMMY,
    check_csrf,
    decode_access,
    digest,
    issue_access,
    pseudonym,
    require_live_session,
    verify_password,
)
from app.modules.identity.models import AuthSession, LoginBucket, RefreshToken, User, UserRole
from app.modules.system.models import AuditLog

if TYPE_CHECKING:
    from app.modules.risk.controls.access import Actor

TokenResult = tuple[str, str, str, datetime]


def signing_key(config: Settings) -> str:
    if config.auth_signing_key is None:
        raise HTTPException(503, "Authentication is not configured")
    return config.auth_signing_key.get_secret_value()


def audit(
    session: Session,
    request: Request | None,
    action: str,
    object_id: UUID | None,
    actor: "Actor | None" = None,
    outcome: str = "success",
    metadata: dict[str, Any] | None = None,
) -> None:
    session.add(
        AuditLog(
            actor_id=actor.id if actor else None,
            actor_role=actor.role if actor else None,
            action=action,
            object_type="identity",
            object_id=object_id,
            request_id=UUID(request.state.request_id) if request else uuid4(),
            outcome=outcome,
            safe_metadata=metadata or {},
        )
    )


def active_user(session: Session, user_id: UUID, config: Settings) -> User:
    user = session.get(User, user_id)
    if user is None or not user.is_active or (config.environment == "production" and user.is_demo):
        raise HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"})
    if session.scalar(select(UserRole.id).where(UserRole.user_id == user.id)) is None:
        raise HTTPException(401, "Invalid credentials")
    from app.modules.risk.controls.access import resolve_actor

    try:
        resolve_actor(session, user.id)
    except PermissionError as exc:
        raise HTTPException(401, "Invalid credentials") from exc
    return user


def rate_limit(session: Session, request: Request, email: str) -> None:
    config = request.app.state.settings
    now = datetime.now(UTC)
    window = int(now.timestamp()) // 900
    ip = request.client.host if request.client else "unknown"
    counts: list[tuple[int, int]] = []
    # Never trust arbitrary X-Forwarded-For. All attempts count, including successes.
    for namespace, subject, limit in (
        ("ip", ip, 20),
        ("pair", f"{ip}:{email}", 5),
        ("account", email, 100),
    ):
        key = pseudonym(signing_key(config), f"login:{window}:{namespace}:{subject}")
        statement = (
            insert(LoginBucket)
            .values(
                bucket_key=key,
                attempts=1,
                expires_at=datetime.fromtimestamp((window + 1) * 900, UTC),
            )
            .on_conflict_do_update(
                index_elements=[LoginBucket.bucket_key],
                set_={"attempts": LoginBucket.attempts + 1, "updated_at": now},
            )
            .returning(LoginBucket.attempts)
        )
        attempts = session.scalar(statement)
        if attempts is None:
            raise RuntimeError("Login counter publication missing")
        counts.append((attempts, limit))
    session.execute(delete(LoginBucket).where(LoginBucket.expires_at < now - timedelta(days=1)))
    blocked = any(count > limit for count, limit in counts)
    if blocked:
        audit(session, request, "auth.login_limited", None, outcome="failure")
    # Persist counters before password verification, including failed login responses.
    session.commit()
    if blocked:
        raise HTTPException(
            429,
            "Too many login attempts",
            headers={"Retry-After": str(900 - int(now.timestamp()) % 900)},
        )


def new_refresh(session: Session, family: AuthSession) -> str:
    token = secrets.token_urlsafe(32)
    session.add(
        RefreshToken(session_id=family.id, token_hash=digest(token), expires_at=family.expires_at)
    )
    return token


def login(session: Session, request: Request, email: str, password: str) -> TokenResult:
    config = request.app.state.settings
    rate_limit(session, request, email)
    user = session.scalar(select(User).where(User.email == email))
    original_hash = user.password_hash if user else DUMMY
    valid = verify_password(password, original_hash)
    if (
        not valid
        or user is None
        or not user.is_active
        or (config.environment == "production" and user.is_demo)
    ):
        audit(session, request, "auth.login_failed", None, outcome="failure")
        session.commit()
        raise HTTPException(401, "Invalid credentials")
    active_user(session, user.id, config)
    # Identity lock orders user -> family across login, refresh, and administration.
    session.refresh(user, with_for_update=True)
    if user.password_hash != original_hash:
        raise HTTPException(401, "Invalid credentials")
    active_user(session, user.id, config)
    csrf = secrets.token_urlsafe(32)
    family = AuthSession(
        id=uuid4(),
        user_id=user.id,
        csrf_hash=digest(csrf),
        expires_at=datetime.now(UTC) + timedelta(hours=config.refresh_token_hours),
    )
    session.add(family)
    session.flush()
    raw = new_refresh(session, family)
    from app.modules.risk.controls.access import resolve_actor

    actor = resolve_actor(session, user.id)
    audit(session, request, "auth.login", family.id, actor)
    access = issue_access(signing_key(config), user.id, family.id, config.access_token_minutes)
    session.commit()
    return access, raw, csrf, family.expires_at


def authenticated_session(session: Session, request: Request, raw: str) -> AuthSession:
    config = request.app.state.settings
    try:
        claims = decode_access(signing_key(config), raw)
        family = session.get(AuthSession, UUID(claims["sid"]))
        if family is None or family.user_id != UUID(claims["sub"]):
            raise PermissionError("Unknown session")
        require_live_session(family.revoked_at, family.expires_at, datetime.now(UTC))
        active_user(session, family.user_id, config)
        return family
    except (ValueError, PermissionError) as exc:
        raise HTTPException(
            401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"}
        ) from exc


def cookie_family(session: Session, request: Request) -> tuple[AuthSession, RefreshToken]:
    raw = request.cookies.get("risklens_refresh", "")
    if not raw or len(raw) > 128:
        raise HTTPException(401, "Invalid credentials")
    token = session.scalar(select(RefreshToken).where(RefreshToken.token_hash == digest(raw)))
    if token is None:
        raise HTTPException(401, "Invalid credentials")
    family = session.get(AuthSession, token.session_id)
    if family is None:
        raise HTTPException(401, "Invalid credentials")
    # Serialize role/deactivation/password updates with refresh. Then lock family and token.
    user = session.get(User, family.user_id)
    if user is None:
        raise HTTPException(401, "Invalid credentials")
    session.refresh(user, with_for_update=True)
    session.refresh(family, with_for_update=True)
    session.refresh(token, with_for_update=True)
    try:
        check_csrf(
            family.csrf_hash,
            request.cookies.get("risklens_csrf", ""),
            request.headers.get("X-CSRF-Token", ""),
        )
        require_live_session(family.revoked_at, family.expires_at, datetime.now(UTC))
    except PermissionError as exc:
        raise HTTPException(403, "Request denied") from exc
    if token.used_at is not None:
        family.revoked_at = datetime.now(UTC)
        audit(session, request, "auth.refresh_replay", family.id, outcome="failure")
        session.commit()  # Revocation must survive the error response.
        raise HTTPException(401, "Invalid credentials")
    if token.expires_at <= datetime.now(UTC):
        raise HTTPException(401, "Invalid credentials")
    active_user(session, family.user_id, request.app.state.settings)
    return family, token


def refresh(session: Session, request: Request) -> TokenResult:
    family, old = cookie_family(session, request)
    old.used_at = datetime.now(UTC)
    raw = new_refresh(session, family)
    config = request.app.state.settings
    access = issue_access(
        signing_key(config), family.user_id, family.id, config.access_token_minutes
    )
    from app.modules.risk.controls.access import resolve_actor

    audit(session, request, "auth.refresh", family.id, resolve_actor(session, family.user_id))
    session.commit()
    return access, raw, request.cookies["risklens_csrf"], family.expires_at


def revoke_user(session: Session, user_id: UUID) -> None:
    session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
