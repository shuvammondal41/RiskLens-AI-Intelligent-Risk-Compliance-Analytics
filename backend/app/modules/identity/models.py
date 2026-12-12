from __future__ import annotations

from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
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
    """Application identities; no authentication API is implemented."""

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
