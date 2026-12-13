from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.enums import AccessRole
from app.core.model import Record, sql_enum


class Department(Record, Base):
    """Organization departments and cost centers."""

    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("code", name="uq_departments_01"),)

    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(160))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"), default=True)


class User(Record, Base):
    """Application identities; credentials never appear in API responses."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_01"),
        ForeignKeyConstraint(
            ["department_id"], ["departments.id"], name="fk_users_01", ondelete="RESTRICT"
        ),
        CheckConstraint(
            "email = lower(email) AND length(trim(email)) > 0", name="normalized_email"
        ),
        Index("ix_users_01", "department_id"),
    )

    department_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    email: Mapped[str] = mapped_column(String(320))
    display_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"), default=True)

    is_demo: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False)

    department: Mapped[Department | None] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [User.department_id]
    )


class Role(Record, Base):
    """Fixed access role definitions."""

    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("code", name="uq_roles_01"),)

    code: Mapped[AccessRole] = mapped_column(sql_enum(AccessRole, "code"))
    name: Mapped[str] = mapped_column(String(80))


class UserRole(Record, Base):
    """Current role assignment; one active role per user."""

    __tablename__ = "user_roles"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_user_roles_01"),
        ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_user_roles_01", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["role_id"], ["roles.id"], name="fk_user_roles_02", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["granted_by_id"], ["users.id"], name="fk_user_roles_03", ondelete="RESTRICT"
        ),
        Index("ix_user_roles_01", "user_id"),
        Index("ix_user_roles_02", "role_id"),
        Index("ix_user_roles_03", "granted_by_id"),
    )

    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    role_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    granted_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))

    user: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [UserRole.user_id]
    )
    role: Mapped[Role] = relationship(
        "Role", viewonly=True, foreign_keys=lambda: [UserRole.role_id]
    )
    granted_by: Mapped[User | None] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [UserRole.granted_by_id]
    )


class AuthSession(Record, Base):
    """Revocable absolute-lifetime session, checked on every authenticated request."""

    __tablename__ = "auth_sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_auth_sessions_01", ondelete="RESTRICT"
        ),
        CheckConstraint("expires_at > created_at", name="expiry"),
        CheckConstraint("csrf_hash ~ '^[0-9a-f]{64}$'", name="csrf_hash"),
        Index("ix_auth_sessions_01", "user_id"),
    )
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    csrf_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [AuthSession.user_id]
    )


class RefreshToken(Record, Base):
    """Only hashes are stored; spent tokens retained to detect family replay."""

    __tablename__ = "refresh_tokens"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id"], ["auth_sessions.id"], name="fk_refresh_tokens_01", ondelete="RESTRICT"
        ),
        UniqueConstraint("token_hash", name="uq_refresh_tokens_hash"),
        CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name="token_hash"),
        CheckConstraint("expires_at > created_at", name="expiry"),
        Index("ix_refresh_tokens_01", "session_id"),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    token_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    session: Mapped[AuthSession] = relationship(
        "AuthSession", viewonly=True, foreign_keys=lambda: [RefreshToken.session_id]
    )


class LoginBucket(Record, Base):
    """Cross-worker fixed-window counters; keys are HMAC pseudonyms, never raw identities/IPs."""

    __tablename__ = "login_buckets"
    __table_args__ = (
        UniqueConstraint("bucket_key", name="uq_login_buckets_key"),
        CheckConstraint("attempts > 0", name="attempts"),
        CheckConstraint("bucket_key ~ '^[0-9a-f]{64}$'", name="bucket_key"),
        Index("ix_login_buckets_expiry", "expires_at"),
    )
    bucket_key: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
