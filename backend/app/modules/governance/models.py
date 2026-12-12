from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.model import Record

if TYPE_CHECKING:
    from app.modules.identity.models import Department, User
    from app.modules.system.models import DatasetGenerationRun


class IngestionUpload(Record, Base):
    __tablename__ = "ingestion_uploads"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_ingestion_uploads_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["uploaded_by_id"], ["users.id"], name="fk_ingestion_uploads_02", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name="fk_ingestion_uploads_03",
            ondelete="RESTRICT",
        ),
        CheckConstraint("file_hash ~ '^[0-9a-f]{64}$'", name="file_hash"),
        CheckConstraint("octet_length(content) BETWEEN 1 AND 5242880", name="size"),
        CheckConstraint("format IN ('csv', 'xlsx')", name="format"),
        CheckConstraint("jsonb_typeof(manifest) = 'object'", name="manifest"),
        CheckConstraint(
            "jsonb_typeof(rows) = 'array' AND jsonb_array_length(rows) BETWEEN 1 AND 10000",
            name="rows",
        ),
        Index("ix_ingestion_uploads_01", "dataset_id"),
        Index("ix_ingestion_uploads_02", "uploaded_by_id"),
        Index("ix_ingestion_uploads_03", "department_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    uploaded_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    department_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    filename: Mapped[str] = mapped_column(String(160))
    format: Mapped[str] = mapped_column(String(8))
    file_hash: Mapped[str] = mapped_column(String(64))
    content: Mapped[bytes] = mapped_column(LargeBinary)
    manifest: Mapped[dict[str, Any]] = mapped_column(JSONB)
    rows: Mapped[list[dict[str, str]]] = mapped_column(JSONB)

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [IngestionUpload.dataset_id]
    )

    uploaded_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [IngestionUpload.uploaded_by_id]
    )

    department: Mapped[Department | None] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [IngestionUpload.department_id]
    )


class QualityValidationRun(Record, Base):
    __tablename__ = "quality_validation_runs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["upload_id"],
            ["ingestion_uploads.id"],
            name="fk_quality_validation_runs_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["requested_by_id"],
            ["users.id"],
            name="fk_quality_validation_runs_02",
            ondelete="RESTRICT",
        ),
        CheckConstraint("fingerprint ~ '^[0-9a-f]{64}$'", name="fingerprint"),
        CheckConstraint("jsonb_typeof(report) = 'object'", name="report"),
        UniqueConstraint("fingerprint", name="uq_quality_validation_fingerprint"),
        Index("ix_quality_validation_runs_01", "upload_id"),
        Index("ix_quality_validation_runs_02", "requested_by_id"),
    )

    upload_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    requested_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    fingerprint: Mapped[str] = mapped_column(String(64))
    report: Mapped[dict[str, Any]] = mapped_column(JSONB)

    upload: Mapped[IngestionUpload] = relationship(
        "IngestionUpload", viewonly=True, foreign_keys=lambda: [QualityValidationRun.upload_id]
    )

    requested_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [QualityValidationRun.requested_by_id]
    )


class QualityExceptionReview(Record, Base):
    __tablename__ = "quality_exception_reviews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id"],
            ["quality_validation_runs.id"],
            name="fk_quality_exception_reviews_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["reviewer_id"],
            ["users.id"],
            name="fk_quality_exception_reviews_02",
            ondelete="RESTRICT",
        ),
        CheckConstraint("row_number BETWEEN 2 AND 10001", name="row_number"),
        CheckConstraint(
            "decision IN ('confirmed_invalid', 'accepted_for_investigation', 'needs_information')",
            name="decision",
        ),
        CheckConstraint("length(trim(rationale)) BETWEEN 1 AND 2000", name="rationale"),
        Index("ix_quality_exception_reviews_01", "run_id"),
        Index("ix_quality_exception_reviews_02", "reviewer_id"),
    )

    run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    reviewer_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    row_number: Mapped[int] = mapped_column(Integer)
    decision: Mapped[str] = mapped_column(String(40))
    rationale: Mapped[str] = mapped_column(Text)

    run: Mapped[QualityValidationRun] = relationship(
        "QualityValidationRun", viewonly=True, foreign_keys=lambda: [QualityExceptionReview.run_id]
    )

    reviewer: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [QualityExceptionReview.reviewer_id]
    )
