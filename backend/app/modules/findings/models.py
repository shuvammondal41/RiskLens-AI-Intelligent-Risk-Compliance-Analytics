from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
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
from app.core.enums import ActionStatus, AuditStatus, FindingStatus, Severity
from app.core.model import Record, sql_enum

if TYPE_CHECKING:
    from app.modules.identity.models import User
    from app.modules.intelligence.models import DocumentChunk
    from app.modules.p2p.models import Invoice, Payment
    from app.modules.risk.models import ControlViolation, RiskAssessment
    from app.modules.system.models import DatasetGenerationRun


class AuditEngagement(Record, Base):
    """Audit scope, timing and accountable lead."""

    __tablename__ = "audit_engagements"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_audit_engagements_01"),
        UniqueConstraint("dataset_id", "code", name="uq_audit_engagements_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_audit_engagements_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["lead_id"], ["users.id"], name="fk_audit_engagements_02", ondelete="RESTRICT"
        ),
        CheckConstraint("period_end >= period_start", name="period_order"),
        Index("ix_audit_engagements_01", "dataset_id"),
        Index("ix_audit_engagements_02", "lead_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    code: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    scope: Mapped[str] = mapped_column(Text)
    lead_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    status: Mapped[AuditStatus] = mapped_column(
        sql_enum(AuditStatus, "status"),
        server_default=text("'planned'"),
        default=AuditStatus.PLANNED,
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [AuditEngagement.dataset_id]
    )
    lead: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [AuditEngagement.lead_id]
    )


class AuditFinding(Record, Base):
    """Human-reviewed findings and independent closure."""

    __tablename__ = "audit_findings"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_audit_findings_01"),
        UniqueConstraint("dataset_id", "engagement_id", "id", name="uq_audit_findings_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_audit_findings_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "engagement_id"],
            ["audit_engagements.dataset_id", "audit_engagements.id"],
            name="fk_audit_findings_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "assessment_id"],
            ["risk_assessments.dataset_id", "risk_assessments.id"],
            name="fk_audit_findings_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["created_by_id"], ["users.id"], name="fk_audit_findings_04", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name="fk_audit_findings_05", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["reviewed_by_id"], ["users.id"], name="fk_audit_findings_06", ondelete="RESTRICT"
        ),
        CheckConstraint(
            "reviewed_by_id IS NULL OR (reviewed_by_id <> created_by_id AND "
            "reviewed_by_id <> owner_id)",
            name="independent_review",
        ),
        CheckConstraint(
            "status <> 'closed' OR (reviewed_by_id IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="closed_review",
        ),
        CheckConstraint("lock_version > 0", name="lock_version"),
        Index("ix_audit_findings_01", "dataset_id"),
        Index("ix_audit_findings_02", "dataset_id", "engagement_id"),
        Index("ix_audit_findings_03", "dataset_id", "assessment_id"),
        Index("ix_audit_findings_04", "created_by_id"),
        Index("ix_audit_findings_05", "owner_id"),
        Index("ix_audit_findings_06", "reviewed_by_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    engagement_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    assessment_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    recommendation: Mapped[str] = mapped_column(Text)
    severity: Mapped[Severity] = mapped_column(sql_enum(Severity, "severity"))
    status: Mapped[FindingStatus] = mapped_column(
        sql_enum(FindingStatus, "status"), server_default=text("'open'"), default=FindingStatus.OPEN
    )
    created_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    reviewed_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_date: Mapped[date] = mapped_column(Date)
    lock_version: Mapped[int] = mapped_column(Integer, server_default=text("1"), default=1)

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [AuditFinding.dataset_id]
    )
    engagement: Mapped[AuditEngagement] = relationship(
        "AuditEngagement",
        viewonly=True,
        foreign_keys=lambda: [AuditFinding.dataset_id, AuditFinding.engagement_id],
    )
    assessment: Mapped[RiskAssessment | None] = relationship(
        "RiskAssessment",
        viewonly=True,
        foreign_keys=lambda: [AuditFinding.dataset_id, AuditFinding.assessment_id],
    )
    created_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [AuditFinding.created_by_id]
    )
    owner: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [AuditFinding.owner_id]
    )
    reviewed_by: Mapped[User | None] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [AuditFinding.reviewed_by_id]
    )


class EvidenceRecord(Record, Base):
    """Append-only evidence links/checksums within an audit engagement."""

    __tablename__ = "evidence_records"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_evidence_records_01"),
        UniqueConstraint("dataset_id", "finding_id", "id", name="uq_evidence_records_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_evidence_records_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "engagement_id"],
            ["audit_engagements.dataset_id", "audit_engagements.id"],
            name="fk_evidence_records_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "engagement_id", "finding_id"],
            ["audit_findings.dataset_id", "audit_findings.engagement_id", "audit_findings.id"],
            name="fk_evidence_records_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "control_violation_id"],
            ["control_violations.dataset_id", "control_violations.id"],
            name="fk_evidence_records_04",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "invoice_id"],
            ["invoices.dataset_id", "invoices.id"],
            name="fk_evidence_records_05",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "payment_id"],
            ["payments.dataset_id", "payments.id"],
            name="fk_evidence_records_06",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_chunk_id"],
            ["document_chunks.id"],
            name="fk_evidence_records_07",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["collected_by_id"], ["users.id"], name="fk_evidence_records_08", ondelete="RESTRICT"
        ),
        CheckConstraint("checksum ~ '^[0-9a-f]{64}$'", name="checksum_sha256"),
        Index("ix_evidence_records_01", "dataset_id"),
        Index("ix_evidence_records_02", "dataset_id", "engagement_id"),
        Index("ix_evidence_records_03", "dataset_id", "engagement_id", "finding_id"),
        Index("ix_evidence_records_04", "dataset_id", "control_violation_id"),
        Index("ix_evidence_records_05", "dataset_id", "invoice_id"),
        Index("ix_evidence_records_06", "dataset_id", "payment_id"),
        Index("ix_evidence_records_07", "document_chunk_id"),
        Index("ix_evidence_records_08", "collected_by_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    engagement_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    finding_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    control_violation_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    invoice_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    payment_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    document_chunk_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    collected_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    title: Mapped[str] = mapped_column(String(200))
    storage_key: Mapped[str] = mapped_column(Text)
    checksum: Mapped[str] = mapped_column(String(64))

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [EvidenceRecord.dataset_id]
    )
    engagement: Mapped[AuditEngagement] = relationship(
        "AuditEngagement",
        viewonly=True,
        foreign_keys=lambda: [EvidenceRecord.dataset_id, EvidenceRecord.engagement_id],
    )
    finding: Mapped[AuditFinding | None] = relationship(
        "AuditFinding",
        viewonly=True,
        foreign_keys=lambda: [
            EvidenceRecord.dataset_id,
            EvidenceRecord.engagement_id,
            EvidenceRecord.finding_id,
        ],
    )
    control_violation: Mapped[ControlViolation | None] = relationship(
        "ControlViolation",
        viewonly=True,
        foreign_keys=lambda: [EvidenceRecord.dataset_id, EvidenceRecord.control_violation_id],
    )
    invoice: Mapped[Invoice | None] = relationship(
        "Invoice",
        viewonly=True,
        foreign_keys=lambda: [EvidenceRecord.dataset_id, EvidenceRecord.invoice_id],
    )
    payment: Mapped[Payment | None] = relationship(
        "Payment",
        viewonly=True,
        foreign_keys=lambda: [EvidenceRecord.dataset_id, EvidenceRecord.payment_id],
    )
    document_chunk: Mapped[DocumentChunk | None] = relationship(
        "DocumentChunk", viewonly=True, foreign_keys=lambda: [EvidenceRecord.document_chunk_id]
    )
    collected_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [EvidenceRecord.collected_by_id]
    )


class RemediationAction(Record, Base):
    """Assigned finding remediation and reviewable completion evidence."""

    __tablename__ = "remediation_actions"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_remediation_actions_01"),
        UniqueConstraint("dataset_id", "finding_id", "id", name="uq_remediation_actions_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_remediation_actions_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "finding_id"],
            ["audit_findings.dataset_id", "audit_findings.id"],
            name="fk_remediation_actions_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["assigned_to_id"], ["users.id"], name="fk_remediation_actions_03", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["dataset_id", "finding_id", "evidence_id"],
            ["evidence_records.dataset_id", "evidence_records.finding_id", "evidence_records.id"],
            name="fk_remediation_actions_04",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status <> 'completed' OR (completed_at IS NOT NULL AND evidence_id IS NOT NULL)",
            name="completion_evidence",
        ),
        Index("ix_remediation_actions_01", "dataset_id"),
        Index("ix_remediation_actions_02", "dataset_id", "finding_id"),
        Index("ix_remediation_actions_03", "assigned_to_id"),
        Index("ix_remediation_actions_04", "dataset_id", "finding_id", "evidence_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    finding_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    assigned_to_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    description: Mapped[str] = mapped_column(Text)
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[ActionStatus] = mapped_column(
        sql_enum(ActionStatus, "status"), server_default=text("'open'"), default=ActionStatus.OPEN
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    evidence_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [RemediationAction.dataset_id]
    )
    finding: Mapped[AuditFinding] = relationship(
        "AuditFinding",
        viewonly=True,
        foreign_keys=lambda: [RemediationAction.dataset_id, RemediationAction.finding_id],
    )
    assigned_to: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [RemediationAction.assigned_to_id]
    )
    evidence: Mapped[EvidenceRecord | None] = relationship(
        "EvidenceRecord",
        viewonly=True,
        foreign_keys=lambda: [
            RemediationAction.dataset_id,
            RemediationAction.finding_id,
            RemediationAction.evidence_id,
        ],
    )


class ManagementResponse(Record, Base):
    """Append-only management responses and optional action references."""

    __tablename__ = "management_responses"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_management_responses_01"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_management_responses_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "finding_id"],
            ["audit_findings.dataset_id", "audit_findings.id"],
            name="fk_management_responses_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "finding_id", "remediation_action_id"],
            [
                "remediation_actions.dataset_id",
                "remediation_actions.finding_id",
                "remediation_actions.id",
            ],
            name="fk_management_responses_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["author_id"], ["users.id"], name="fk_management_responses_04", ondelete="RESTRICT"
        ),
        Index("ix_management_responses_01", "dataset_id"),
        Index("ix_management_responses_02", "dataset_id", "finding_id"),
        Index("ix_management_responses_03", "dataset_id", "finding_id", "remediation_action_id"),
        Index("ix_management_responses_04", "author_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    finding_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    remediation_action_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    author_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    response: Mapped[str] = mapped_column(Text)
    responded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [ManagementResponse.dataset_id]
    )
    finding: Mapped[AuditFinding] = relationship(
        "AuditFinding",
        viewonly=True,
        foreign_keys=lambda: [ManagementResponse.dataset_id, ManagementResponse.finding_id],
    )
    remediation_action: Mapped[RemediationAction | None] = relationship(
        "RemediationAction",
        viewonly=True,
        foreign_keys=lambda: [
            ManagementResponse.dataset_id,
            ManagementResponse.finding_id,
            ManagementResponse.remediation_action_id,
        ],
    )
    author: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ManagementResponse.author_id]
    )
