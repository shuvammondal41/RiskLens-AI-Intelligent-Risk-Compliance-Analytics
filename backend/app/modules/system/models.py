from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.enums import AccessRole, AuditOutcome, DatasetStatus
from app.core.model import Record, sql_enum

if TYPE_CHECKING:
    from app.modules.identity.models import User


class DatasetGenerationRun(Record, Base):
    """A reproducible generation/import manifest and its snapshot identity."""

    __tablename__ = "dataset_generation_runs"
    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_dataset_generation_runs_01"),
        ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name="fk_dataset_generation_runs_01",
            ondelete="RESTRICT",
        ),
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("reporting_end >= reporting_start", name="reporting_window"),
        CheckConstraint("record_count IS NULL OR record_count >= 0", name="record_count"),
        CheckConstraint(
            "status <> 'ready' OR (output_checksum IS NOT NULL AND record_count IS "
            "NOT NULL AND completed_at IS NOT NULL)",
            name="ready_manifest",
        ),
        CheckConstraint("jsonb_typeof(config) = 'object'", name="config_object"),
        CheckConstraint("config_hash ~ '^[0-9a-f]{64}$'", name="config_hash_sha256"),
        CheckConstraint("output_checksum ~ '^[0-9a-f]{64}$'", name="output_checksum_sha256"),
        Index("ix_dataset_generation_runs_01", "created_by_id"),
    )

    name: Mapped[str] = mapped_column(String(120))
    version: Mapped[int] = mapped_column(Integer)
    seed: Mapped[int] = mapped_column(BigInteger)
    generator_version: Mapped[str] = mapped_column(String(80))
    schema_version: Mapped[str] = mapped_column(String(40))
    config_hash: Mapped[str] = mapped_column(String(64))
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), default=dict
    )
    output_checksum: Mapped[str | None] = mapped_column(String(64))
    reporting_start: Mapped[date] = mapped_column(Date)
    reporting_end: Mapped[date] = mapped_column(Date)
    status: Mapped[DatasetStatus] = mapped_column(
        sql_enum(DatasetStatus, "status"),
        server_default=text("'draft'"),
        default=DatasetStatus.DRAFT,
    )
    record_count: Mapped[int | None] = mapped_column(BigInteger)
    created_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_by: Mapped[User | None] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [DatasetGenerationRun.created_by_id]
    )


class StagingRecord(Record, Base):
    """Malformed source payloads preserved separately from canonical relations."""

    __tablename__ = "staging_records"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_staging_records_01"),
        UniqueConstraint(
            "dataset_id", "entity_type", "source_record_id", name="uq_staging_records_02"
        ),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_staging_records_01",
            ondelete="RESTRICT",
        ),
        Index("ix_staging_records_01", "dataset_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    entity_type: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    errors: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), default=dict
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [StagingRecord.dataset_id]
    )


class AuditLog(Record, Base):
    """Append-only safe security/action metadata, outside source dataset immutability."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_audit_logs_01", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_audit_logs_02",
            ondelete="RESTRICT",
        ),
        CheckConstraint("jsonb_typeof(safe_metadata) = 'object'", name="safe_metadata_object"),
        CheckConstraint("actor_id IS NULL OR actor_role IS NOT NULL", name="actor_role_snapshot"),
        Index("ix_audit_logs_01", "actor_id"),
        Index("ix_audit_logs_02", "dataset_id"),
        Index("ix_audit_logs_03", "created_at"),
        Index("ix_audit_logs_04", "request_id"),
    )

    actor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    actor_role: Mapped[AccessRole | None] = mapped_column(sql_enum(AccessRole, "actor_role"))
    dataset_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    action: Mapped[str] = mapped_column(String(120))
    object_type: Mapped[str] = mapped_column(String(80))
    object_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    request_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    outcome: Mapped[AuditOutcome] = mapped_column(sql_enum(AuditOutcome, "outcome"))
    safe_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), default=dict
    )

    actor: Mapped[User | None] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [AuditLog.actor_id]
    )
    dataset: Mapped[DatasetGenerationRun | None] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [AuditLog.dataset_id]
    )


class ApplicationSetting(Record, Base):
    """Versioned nonsecret application policy settings."""

    __tablename__ = "application_settings"
    __table_args__ = (
        UniqueConstraint("namespace", "key", name="uq_application_settings_01"),
        ForeignKeyConstraint(
            ["updated_by_id"], ["users.id"], name="fk_application_settings_01", ondelete="RESTRICT"
        ),
        CheckConstraint("version > 0", name="version_positive"),
        Index("ix_application_settings_01", "updated_by_id"),
    )

    namespace: Mapped[str] = mapped_column(String(80))
    key: Mapped[str] = mapped_column(String(120))
    value: Mapped[dict[str, Any]] = mapped_column(JSONB)
    version: Mapped[int] = mapped_column(Integer, server_default=text("1"), default=1)
    updated_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))

    updated_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ApplicationSetting.updated_by_id]
    )
