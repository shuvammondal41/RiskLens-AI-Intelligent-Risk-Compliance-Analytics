from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.model import Record


class ModelGovernance(Record, Base):
    __tablename__ = "model_governance"
    __table_args__ = (
        UniqueConstraint("model_version_id", name="uq_model_governance_01"),
        ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name="fk_model_governance_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name="fk_model_governance_02", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name="fk_model_governance_03",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "state IN ('experimental','under_review','approved','deprecated','retired')",
            name="state",
        ),
        CheckConstraint("revision > 0", name="revision"),
        CheckConstraint("jsonb_typeof(card) = 'object'", name="card"),
        CheckConstraint("jsonb_typeof(policy) = 'object'", name="policy"),
        CheckConstraint(
            "approved_digest IS NULL OR approved_digest ~ '^[0-9a-f]{64}$'", name="digest"
        ),
        CheckConstraint(
            "state <> 'approved' OR (next_review IS NOT NULL AND approved_digest IS NOT NULL)",
            name="approval",
        ),
        Index("ix_model_governance_01", "model_version_id"),
        Index("ix_model_governance_02", "owner_id"),
        Index("ix_model_governance_03", "department_id"),
    )
    model_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    department_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    state: Mapped[str] = mapped_column(String(24))
    revision: Mapped[int] = mapped_column(Integer)
    card: Mapped[dict[str, Any]] = mapped_column(JSONB)
    policy: Mapped[dict[str, Any]] = mapped_column(JSONB)
    next_review: Mapped[date | None] = mapped_column(Date)
    approved_digest: Mapped[str | None] = mapped_column(String(64))
    model_version: Mapped[Any] = relationship(
        "ModelVersion", viewonly=True, foreign_keys=lambda: [ModelGovernance.model_version_id]
    )
    owner: Mapped[Any] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ModelGovernance.owner_id]
    )
    department: Mapped[Any] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [ModelGovernance.department_id]
    )


class ModelGovernanceEvent(Record, Base):
    __tablename__ = "model_governance_events"
    __table_args__ = (
        UniqueConstraint("governance_id", "revision", name="uq_model_governance_events_01"),
        ForeignKeyConstraint(
            ["governance_id"],
            ["model_governance.id"],
            name="fk_model_governance_events_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_model_governance_events_02", ondelete="RESTRICT"
        ),
        CheckConstraint("revision > 0", name="revision"),
        CheckConstraint("jsonb_typeof(snapshot) = 'object'", name="snapshot"),
        Index("ix_model_governance_events_01", "governance_id"),
        Index("ix_model_governance_events_02", "actor_id"),
    )
    governance_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    actor_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    revision: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(64))
    rationale: Mapped[str] = mapped_column(Text)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)
    governance: Mapped[Any] = relationship(
        "ModelGovernance", viewonly=True, foreign_keys=lambda: [ModelGovernanceEvent.governance_id]
    )
    actor: Mapped[Any] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ModelGovernanceEvent.actor_id]
    )


class ModelIssue(Record, Base):
    __tablename__ = "model_issues"
    __table_args__ = (
        ForeignKeyConstraint(
            ["governance_id"],
            ["model_governance.id"],
            name="fk_model_issues_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name="fk_model_issues_02", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["opened_by_id"], ["users.id"], name="fk_model_issues_03", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["closed_by_id"], ["users.id"], name="fk_model_issues_04", ondelete="RESTRICT"
        ),
        CheckConstraint("kind IN ('risk','incident')", name="kind"),
        CheckConstraint("severity IN ('low','moderate','high','critical')", name="severity"),
        CheckConstraint("status IN ('open','mitigating','resolved','accepted')", name="status"),
        CheckConstraint("jsonb_typeof(details) = 'object'", name="details"),
        CheckConstraint(
            "(status IN ('open','mitigating') AND closed_by_id IS NULL) OR (status IN "
            "('resolved','accepted') AND closed_by_id IS NOT NULL AND closed_by_id <> "
            "owner_id AND closed_by_id <> opened_by_id AND (status <> 'accepted' OR kind"
            " = 'risk'))",
            name="closure",
        ),
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 200", name="title"),
        Index("ix_model_issues_01", "governance_id"),
        Index("ix_model_issues_02", "owner_id"),
        Index("ix_model_issues_03", "opened_by_id"),
        Index("ix_model_issues_04", "closed_by_id"),
    )
    governance_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    opened_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    closed_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    kind: Mapped[str] = mapped_column(String(16))
    severity: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(200))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB)
    due_date: Mapped[date] = mapped_column(Date)
    governance: Mapped[Any] = relationship(
        "ModelGovernance", viewonly=True, foreign_keys=lambda: [ModelIssue.governance_id]
    )
    owner: Mapped[Any] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ModelIssue.owner_id]
    )
    opened_by: Mapped[Any] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ModelIssue.opened_by_id]
    )
    closed_by: Mapped[Any] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ModelIssue.closed_by_id]
    )
