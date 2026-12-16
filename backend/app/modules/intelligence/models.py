from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.enums import DocumentStatus, EvaluationStatus, ModelStatus
from app.core.model import Record, sql_enum

if TYPE_CHECKING:
    from app.modules.identity.models import Department, Role, User
    from app.modules.system.models import DatasetGenerationRun


class ComplianceDocument(Record, Base):
    """Original/public policy document versions and provenance."""

    __tablename__ = "compliance_documents"
    __table_args__ = (
        UniqueConstraint("document_key", "version", name="uq_compliance_documents_01"),
        ForeignKeyConstraint(
            ["uploaded_by_id"], ["users.id"], name="fk_compliance_documents_01", ondelete="RESTRICT"
        ),
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("content_checksum ~ '^[0-9a-f]{64}$'", name="content_checksum_sha256"),
        Index("ix_compliance_documents_01", "uploaded_by_id"),
        ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name="fk_compliance_documents_department",
            ondelete="RESTRICT",
        ),
        Index("ix_compliance_documents_department", "department_id"),
        CheckConstraint(
            (
                "ingestion_version IS NULL OR (ingestion_version = 1 AND filename IS NOT "
                "NULL AND media_type IS NOT NULL AND media_type IN "
                "('text/plain','application/pdf') AND original_bytes IS NOT NULL AND "
                "octet_length(original_bytes) BETWEEN 1 AND 5242880 AND "
                "ingestion_metadata IS NOT NULL AND jsonb_typeof(ingestion_metadata) = "
                "'object' AND category IS NOT NULL AND sensitivity IS NOT NULL AND "
                "sensitivity IN ('synthetic','internal','restricted'))"
            ),
            name="copilot_context",
        ),
        CheckConstraint(
            (
                "NOT external_allowed OR (sensitivity IS NOT NULL AND sensitivity IN "
                "('synthetic','internal'))"
            ),
            name="external_classification",
        ),
    )

    department_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    filename: Mapped[str | None] = mapped_column(String(160))
    media_type: Mapped[str | None] = mapped_column(String(64))
    original_bytes: Mapped[bytes | None] = mapped_column(LargeBinary)
    ingestion_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    category: Mapped[str | None] = mapped_column(String(80))
    sensitivity: Mapped[str | None] = mapped_column(String(16))
    external_allowed: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    ingestion_version: Mapped[int | None] = mapped_column(Integer)
    department: Mapped[Department | None] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [ComplianceDocument.department_id]
    )

    document_key: Mapped[str] = mapped_column(String(160))
    version: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    source_reference: Mapped[str] = mapped_column(Text)
    content_checksum: Mapped[str] = mapped_column(String(64))
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[DocumentStatus] = mapped_column(
        sql_enum(DocumentStatus, "status"),
        server_default=text("'draft'"),
        default=DocumentStatus.DRAFT,
    )
    uploaded_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))

    uploaded_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ComplianceDocument.uploaded_by_id]
    )


class DocumentRoleAccess(Record, Base):
    """Normalized allowlist per document version; no grant means no access."""

    __tablename__ = "document_role_access"
    __table_args__ = (
        UniqueConstraint("document_id", "role_id", name="uq_document_role_access_01"),
        ForeignKeyConstraint(
            ["document_id"],
            ["compliance_documents.id"],
            name="fk_document_role_access_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["role_id"], ["roles.id"], name="fk_document_role_access_02", ondelete="RESTRICT"
        ),
        Index("ix_document_role_access_01", "document_id"),
        Index("ix_document_role_access_02", "role_id"),
    )

    document_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    role_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))

    document: Mapped[ComplianceDocument] = relationship(
        "ComplianceDocument", viewonly=True, foreign_keys=lambda: [DocumentRoleAccess.document_id]
    )
    role: Mapped[Role] = relationship(
        "Role", viewonly=True, foreign_keys=lambda: [DocumentRoleAccess.role_id]
    )


class DocumentChunk(Record, Base):
    """Policy chunks with versioned optional pgvector embeddings."""

    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_document_chunks_01"),
        UniqueConstraint("document_id", "id", name="uq_document_chunks_document_id"),
        CheckConstraint(
            (
                "(page_number IS NULL AND char_start IS NULL AND char_end IS NULL) OR "
                "(page_number > 0 AND char_start >= 0 AND char_end > char_start AND "
                "page_number IS NOT NULL AND char_start IS NOT NULL AND char_end IS NOT "
                "NULL)"
            ),
            name="source_offsets",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["compliance_documents.id"],
            name="fk_document_chunks_01",
            ondelete="RESTRICT",
        ),
        CheckConstraint("chunk_index >= 0", name="chunk_index"),
        CheckConstraint(
            "embedding_dimensions IS NULL OR embedding_dimensions > 0", name="dimensions_positive"
        ),
        CheckConstraint(
            (
                "embedding IS NULL OR (embedding_model IS NOT NULL AND "
                "embedding_dimensions IS NOT NULL AND vector_dims(embedding) = "
                "embedding_dimensions)"
            ),
            name="embedding_metadata",
        ),
        CheckConstraint("content_checksum ~ '^[0-9a-f]{64}$'", name="content_checksum_sha256"),
        Index("ix_document_chunks_01", "document_id"),
    )

    document_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    page_number: Mapped[int | None] = mapped_column(Integer)
    section: Mapped[str | None] = mapped_column(String(160))
    char_start: Mapped[int | None] = mapped_column(Integer)
    char_end: Mapped[int | None] = mapped_column(Integer)
    chunk_index: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    content_checksum: Mapped[str] = mapped_column(String(64))
    chunker_version: Mapped[str] = mapped_column(String(80))
    embedding_model: Mapped[str | None] = mapped_column(String(160))
    embedding_dimensions: Mapped[int | None] = mapped_column(Integer)
    embedding: Mapped[list[float] | None] = mapped_column(Vector())

    document: Mapped[ComplianceDocument] = relationship(
        "ComplianceDocument", viewonly=True, foreign_keys=lambda: [DocumentChunk.document_id]
    )


class ModelRegistry(Record, Base):
    """Logical ML model identities."""

    __tablename__ = "model_registry"
    __table_args__ = (UniqueConstraint("name", name="uq_model_registry_01"),)

    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)


class ModelVersion(Record, Base):
    """Approved artifact/feature lineage; registry metadata never executes artifacts."""

    __tablename__ = "model_versions"
    __table_args__ = (
        UniqueConstraint("model_id", "version", name="uq_model_versions_01"),
        ForeignKeyConstraint(
            ["model_id"], ["model_registry.id"], name="fk_model_versions_01", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["training_dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_model_versions_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["submitted_by_id"], ["users.id"], name="fk_model_versions_03", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["approved_by_id"], ["users.id"], name="fk_model_versions_04", ondelete="RESTRICT"
        ),
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint(
            "approved_by_id IS NULL OR approved_by_id <> submitted_by_id",
            name="independent_approval",
        ),
        CheckConstraint(
            "status <> 'approved' OR (approved_by_id IS NOT NULL AND approved_at IS NOT NULL)",
            name="approved_evidence",
        ),
        CheckConstraint("artifact_checksum ~ '^[0-9a-f]{64}$'", name="artifact_checksum_sha256"),
        Index("ix_model_versions_01", "model_id"),
        Index("ix_model_versions_02", "training_dataset_id"),
        Index("ix_model_versions_03", "submitted_by_id"),
        Index("ix_model_versions_04", "approved_by_id"),
    )

    model_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    version: Mapped[int] = mapped_column(Integer)
    training_dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    submitted_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    approved_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[ModelStatus] = mapped_column(
        sql_enum(ModelStatus, "status"),
        server_default=text("'registered'"),
        default=ModelStatus.REGISTERED,
    )
    artifact_key: Mapped[str] = mapped_column(Text)
    artifact_checksum: Mapped[str] = mapped_column(String(64))
    feature_schema: Mapped[dict[str, Any]] = mapped_column(JSONB)
    mlflow_run_id: Mapped[str | None] = mapped_column(String(160))

    model: Mapped[ModelRegistry] = relationship(
        "ModelRegistry", viewonly=True, foreign_keys=lambda: [ModelVersion.model_id]
    )
    training_dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun",
        viewonly=True,
        foreign_keys=lambda: [ModelVersion.training_dataset_id],
    )
    submitted_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ModelVersion.submitted_by_id]
    )
    approved_by: Mapped[User | None] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ModelVersion.approved_by_id]
    )


class ModelEvaluation(Record, Base):
    """Frozen dataset/model evaluation metadata; no performance claims implied."""

    __tablename__ = "model_evaluations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name="fk_model_evaluations_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_model_evaluations_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["evaluated_by_id"], ["users.id"], name="fk_model_evaluations_03", ondelete="RESTRICT"
        ),
        CheckConstraint("split_checksum ~ '^[0-9a-f]{64}$'", name="split_checksum_sha256"),
        Index("ix_model_evaluations_dashboard", "dataset_id", "evaluated_at"),
        Index("ix_model_evaluations_01", "model_version_id"),
        Index("ix_model_evaluations_02", "dataset_id"),
        Index("ix_model_evaluations_03", "evaluated_by_id"),
    )

    model_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    split_checksum: Mapped[str] = mapped_column(String(64))
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB)
    evaluated_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[EvaluationStatus] = mapped_column(sql_enum(EvaluationStatus, "status"))

    model_version: Mapped[ModelVersion] = relationship(
        "ModelVersion", viewonly=True, foreign_keys=lambda: [ModelEvaluation.model_version_id]
    )
    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [ModelEvaluation.dataset_id]
    )
    evaluated_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ModelEvaluation.evaluated_by_id]
    )


class DriftReport(Record, Base):
    """Baseline/observed dataset comparison for a model version."""

    __tablename__ = "drift_reports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name="fk_drift_reports_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["baseline_dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_drift_reports_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["observed_dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_drift_reports_03",
            ondelete="RESTRICT",
        ),
        Index("ix_drift_reports_01", "model_version_id"),
        Index("ix_drift_reports_02", "baseline_dataset_id"),
        Index("ix_drift_reports_03", "observed_dataset_id"),
    )

    model_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    baseline_dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    observed_dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[EvaluationStatus] = mapped_column(sql_enum(EvaluationStatus, "status"))

    model_version: Mapped[ModelVersion] = relationship(
        "ModelVersion", viewonly=True, foreign_keys=lambda: [DriftReport.model_version_id]
    )
    baseline_dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun",
        viewonly=True,
        foreign_keys=lambda: [DriftReport.baseline_dataset_id],
    )
    observed_dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun",
        viewonly=True,
        foreign_keys=lambda: [DriftReport.observed_dataset_id],
    )


class AnomalyScoringRun(Record, Base):
    """Bounded durable invoice scoring request; results are recommendations only."""

    __tablename__ = "anomaly_scoring_runs"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_anomaly_scoring_runs_dataset_id"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_anomaly_scoring_runs_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name="fk_anomaly_scoring_runs_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["requested_by_id"],
            ["users.id"],
            name="fk_anomaly_scoring_runs_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name="fk_anomaly_scoring_runs_04",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("fingerprint", name="uq_anomaly_scoring_fingerprint"),
        CheckConstraint("fingerprint ~ '^[0-9a-f]{64}$'", name="fingerprint"),
        CheckConstraint("status IN ('queued', 'succeeded', 'failed')", name="status"),
        CheckConstraint("jsonb_typeof(parameters) = 'object'", name="parameters"),
        CheckConstraint("jsonb_typeof(result) = 'object'", name="result"),
        Index("ix_anomaly_scoring_runs_01", "dataset_id"),
        Index("ix_anomaly_scoring_runs_02", "model_version_id"),
        Index("ix_anomaly_scoring_runs_03", "requested_by_id"),
        Index("ix_anomaly_scoring_runs_04", "department_id"),
    )
    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    model_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    requested_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    department_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    fingerprint: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="queued")
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB)
    result: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [AnomalyScoringRun.dataset_id]
    )
    model_version: Mapped[ModelVersion] = relationship(
        "ModelVersion", viewonly=True, foreign_keys=lambda: [AnomalyScoringRun.model_version_id]
    )
    requested_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [AnomalyScoringRun.requested_by_id]
    )
    department: Mapped[Any] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [AnomalyScoringRun.department_id]
    )


class AnomalyReview(Record, Base):
    __tablename__ = "anomaly_reviews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id"],
            ["anomaly_scoring_runs.id"],
            name="fk_anomaly_reviews_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["reviewer_id"], ["users.id"], name="fk_anomaly_reviews_02", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["invoice_id"], ["invoices.id"], name="fk_anomaly_reviews_03", ondelete="RESTRICT"
        ),
        CheckConstraint(
            "decision IN ('dismissed', 'needs_information', 'escalated_for_investigation')",
            name="decision",
        ),
        CheckConstraint("length(trim(rationale)) BETWEEN 1 AND 2000", name="rationale"),
        Index("ix_anomaly_reviews_01", "run_id"),
        Index("ix_anomaly_reviews_02", "reviewer_id"),
        Index("ix_anomaly_reviews_03", "invoice_id"),
    )
    run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    reviewer_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    invoice_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    decision: Mapped[str] = mapped_column(String(40))
    rationale: Mapped[str] = mapped_column(Text)
    run: Mapped[AnomalyScoringRun] = relationship(
        "AnomalyScoringRun", viewonly=True, foreign_keys=lambda: [AnomalyReview.run_id]
    )
    reviewer: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [AnomalyReview.reviewer_id]
    )

    invoice: Mapped[Any] = relationship(
        "Invoice", viewonly=True, foreign_keys=lambda: [AnomalyReview.invoice_id]
    )


class CopilotEmbedding(Record, Base):
    __tablename__ = "copilot_embeddings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["chunk_id"],
            ["document_chunks.id"],
            name="fk_copilot_embeddings_chunk",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("chunk_id", "profile", name="uq_copilot_embeddings_profile"),
        CheckConstraint("embedding_dimensions BETWEEN 64 AND 3072", name="dimensions"),
        CheckConstraint(
            "vector_dims(embedding) = embedding_dimensions AND vector_norm(embedding) > 0",
            name="vector",
        ),
        Index("ix_copilot_embeddings_chunk", "chunk_id"),
        Index("ix_copilot_embeddings_profile", "profile"),
    )
    chunk_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    profile: Mapped[str] = mapped_column(String(160))
    embedding_dimensions: Mapped[int] = mapped_column(Integer)
    embedding: Mapped[list[float]] = mapped_column(Vector())
    chunk: Mapped[DocumentChunk] = relationship(
        "DocumentChunk", viewonly=True, foreign_keys=lambda: [CopilotEmbedding.chunk_id]
    )


class CopilotConversation(Record, Base):
    __tablename__ = "copilot_conversations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name="fk_copilot_conversations_owner", ondelete="RESTRICT"
        ),
        Index("ix_copilot_conversations_owner", "owner_id"),
    )
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    owner: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [CopilotConversation.owner_id]
    )


class CopilotTurn(Record, Base):
    __tablename__ = "copilot_turns"
    __table_args__ = (
        ForeignKeyConstraint(
            ["conversation_id"],
            ["copilot_conversations.id"],
            name="fk_copilot_turns_conversation",
            ondelete="RESTRICT",
        ),
        CheckConstraint("length(question) BETWEEN 1 AND 2000", name="question"),
        CheckConstraint("jsonb_typeof(response) = 'object'", name="response"),
        Index("ix_copilot_turns_conversation", "conversation_id"),
    )
    conversation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    question: Mapped[str] = mapped_column(Text)
    task: Mapped[str] = mapped_column(String(40))
    retrieval_profile: Mapped[str] = mapped_column(String(160))
    response: Mapped[dict[str, Any]] = mapped_column(JSONB)
    conversation: Mapped[CopilotConversation] = relationship(
        "CopilotConversation", viewonly=True, foreign_keys=lambda: [CopilotTurn.conversation_id]
    )


class CopilotTurnSource(Record, Base):
    __tablename__ = "copilot_turn_sources"
    __table_args__ = (
        ForeignKeyConstraint(
            ["turn_id"],
            ["copilot_turns.id"],
            name="fk_copilot_turn_sources_turn",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_id", "chunk_id"],
            ["document_chunks.document_id", "document_chunks.id"],
            name="fk_copilot_turn_sources_chunk",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("turn_id", "chunk_id", name="uq_copilot_turn_sources_binding"),
        Index("ix_copilot_turn_sources_turn", "turn_id"),
        Index("ix_copilot_turn_sources_chunk", "document_id", "chunk_id"),
    )
    turn_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    document_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    chunk_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    turn: Mapped[CopilotTurn] = relationship(
        "CopilotTurn", viewonly=True, foreign_keys=lambda: [CopilotTurnSource.turn_id]
    )
    chunk: Mapped[DocumentChunk] = relationship(
        "DocumentChunk",
        viewonly=True,
        foreign_keys=lambda: [CopilotTurnSource.document_id, CopilotTurnSource.chunk_id],
    )
