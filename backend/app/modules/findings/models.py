from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.enums import ActionStatus, AuditStatus, FindingStatus, Severity
from app.core.model import Record, sql_enum

if TYPE_CHECKING:
    from app.modules.identity.models import Department, User
    from app.modules.intelligence.models import DocumentChunk
    from app.modules.p2p.models import Invoice, Payment
    from app.modules.risk.models import ControlViolation, RiskAssessment
    from app.modules.system.models import DatasetGenerationRun


class AuditEngagement(Record, Base):
    """Audit scope, timing and accountable lead."""

    __tablename__ = "audit_engagements"
    __table_args__ = (
        ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name="fk_audit_engagements_03",
            ondelete="RESTRICT",
        ),
        CheckConstraint("lock_version > 0", name="lock_version"),
        CheckConstraint(
            "workflow_version IS NULL OR (workflow_version = 1 AND department_id IS NOT"
            " NULL AND objectives IS NOT NULL AND business_processes IS NOT NULL AND "
            "jsonb_typeof(business_processes) = 'array' AND "
            "jsonb_array_length(business_processes) BETWEEN 1 AND 20)",
            name="workflow_context",
        ),
        Index("ix_audit_engagements_03", "department_id"),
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

    department_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    objectives: Mapped[str | None] = mapped_column(Text)
    business_processes: Mapped[list[str] | None] = mapped_column(JSONB)
    lock_version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    workflow_version: Mapped[int | None] = mapped_column(Integer)
    department: Mapped[Department | None] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [AuditEngagement.department_id]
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
        ForeignKeyConstraint(
            ["dataset_id", "source_violation_id"],
            ["control_violations.dataset_id", "control_violations.id"],
            name="fk_audit_findings_07",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "id", "closure_evidence_id"],
            ["evidence_records.dataset_id", "evidence_records.finding_id", "evidence_records.id"],
            name="fk_audit_findings_08",
            ondelete="RESTRICT",
            use_alter=True,
        ),
        UniqueConstraint(
            "dataset_id", "engagement_id", "source_violation_id", name="uq_audit_findings_source"
        ),
        CheckConstraint(
            "(financial_exposure IS NULL) = (exposure_currency IS NULL)", name="exposure_pair"
        ),
        CheckConstraint(
            "financial_exposure IS NULL OR (financial_exposure >= 0 AND "
            "financial_exposure < 'Infinity'::numeric)",
            name="exposure_finite",
        ),
        CheckConstraint(
            "exposure_currency IS NULL OR exposure_currency ~ '^[A-Z]{3}$'",
            name="exposure_currency",
        ),
        CheckConstraint(
            "workflow_version IS NULL OR (workflow_version = 1 AND criteria IS NOT NULL"
            " AND root_cause IS NOT NULL AND business_consequence IS NOT NULL AND "
            "exposure_basis IS NOT NULL)",
            name="workflow_context",
        ),
        CheckConstraint(
            "workflow_version IS NULL OR status <> 'closed' OR closure_evidence_id IS NOT NULL",
            name="closure_evidence",
        ),
        Index("ix_audit_findings_07", "dataset_id", "source_violation_id"),
        Index("ix_audit_findings_08", "dataset_id", "id", "closure_evidence_id"),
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
        Index("ix_audit_findings_dashboard", "dataset_id", "created_at"),
        Index("ix_audit_findings_01", "dataset_id"),
        Index("ix_audit_findings_02", "dataset_id", "engagement_id"),
        Index("ix_audit_findings_03", "dataset_id", "assessment_id"),
        Index("ix_audit_findings_04", "created_by_id"),
        Index("ix_audit_findings_05", "owner_id"),
        Index("ix_audit_findings_06", "reviewed_by_id"),
    )

    source_violation_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    closure_evidence_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    criteria: Mapped[str | None] = mapped_column(Text)
    root_cause: Mapped[str | None] = mapped_column(Text)
    business_consequence: Mapped[str | None] = mapped_column(Text)
    financial_exposure: Mapped[Decimal | None] = mapped_column(Numeric(20, 4, asdecimal=True))
    exposure_currency: Mapped[str | None] = mapped_column(String(3))
    exposure_basis: Mapped[str | None] = mapped_column(Text)
    workflow_version: Mapped[int | None] = mapped_column(Integer)
    source_violation: Mapped[ControlViolation | None] = relationship(
        "ControlViolation",
        viewonly=True,
        foreign_keys=lambda: [AuditFinding.dataset_id, AuditFinding.source_violation_id],
    )
    closure_evidence: Mapped[EvidenceRecord | None] = relationship(
        "EvidenceRecord",
        viewonly=True,
        foreign_keys=lambda: [
            AuditFinding.dataset_id,
            AuditFinding.id,
            AuditFinding.closure_evidence_id,
        ],
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    engagement_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    assessment_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    recommendation: Mapped[str] = mapped_column(Text)
    severity: Mapped[Severity] = mapped_column(sql_enum(Severity, "severity"))
    status: Mapped[FindingStatus] = mapped_column(
        sql_enum(FindingStatus, "status"),
        server_default=text("'draft'"),
        default=FindingStatus.DRAFT,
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
        CheckConstraint("kind IS NULL OR kind IN ('control', 'attachment')", name="kind"),
        CheckConstraint("snapshot IS NULL OR jsonb_typeof(snapshot) = 'object'", name="snapshot"),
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

    kind: Mapped[str | None] = mapped_column(String(16))
    snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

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
        ForeignKeyConstraint(
            ["verified_by_id"], ["users.id"], name="fk_remediation_actions_05", ondelete="RESTRICT"
        ),
        CheckConstraint(
            "workflow_version IS NULL OR (workflow_version = 1 AND progress_percent IS "
            "NOT NULL AND progress_percent BETWEEN 0 AND 100)",
            name="progress",
        ),
        CheckConstraint(
            "workflow_version IS NULL OR status <> 'completed' OR (progress_percent = "
            "100 AND submitted_at IS NOT NULL AND verified_by_id IS NOT NULL AND "
            "verified_at IS NOT NULL AND verified_at >= submitted_at AND verified_by_id"
            " <> assigned_to_id)",
            name="independent_verification",
        ),
        Index("ix_remediation_actions_05", "verified_by_id"),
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
        Index("ix_remediation_dashboard_due", "dataset_id", "due_date"),
        Index("ix_remediation_actions_01", "dataset_id"),
        Index("ix_remediation_actions_02", "dataset_id", "finding_id"),
        Index("ix_remediation_actions_03", "assigned_to_id"),
        Index("ix_remediation_actions_04", "dataset_id", "finding_id", "evidence_id"),
    )

    workflow_version: Mapped[int | None] = mapped_column(Integer)
    progress_percent: Mapped[int | None] = mapped_column(SmallInteger)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by: Mapped[User | None] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [RemediationAction.verified_by_id]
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


class AuditAssignment(Record, Base):
    __tablename__ = "audit_assignments"
    __table_args__ = (
        UniqueConstraint(
            "dataset_id", "engagement_id", "auditor_id", name="uq_audit_assignments_member"
        ),
        ForeignKeyConstraint(
            ["dataset_id", "engagement_id"],
            ["audit_engagements.dataset_id", "audit_engagements.id"],
            name="fk_audit_assignments_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["auditor_id"], ["users.id"], name="fk_audit_assignments_02", ondelete="RESTRICT"
        ),
        Index("ix_audit_assignments_01", "dataset_id", "engagement_id"),
        Index("ix_audit_assignments_02", "auditor_id"),
    )
    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    engagement_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    auditor_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    engagement: Mapped[AuditEngagement] = relationship(
        "AuditEngagement",
        viewonly=True,
        foreign_keys=lambda: [AuditAssignment.dataset_id, AuditAssignment.engagement_id],
    )
    auditor: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [AuditAssignment.auditor_id]
    )


class EvidenceAttachment(Record, Base):
    __tablename__ = "evidence_attachments"
    __table_args__ = (
        UniqueConstraint("evidence_id", name="uq_evidence_attachments_evidence"),
        ForeignKeyConstraint(
            ["evidence_id"],
            ["evidence_records.id"],
            name="fk_evidence_attachments_01",
            ondelete="RESTRICT",
        ),
        CheckConstraint("octet_length(content) BETWEEN 1 AND 5242880", name="size"),
        CheckConstraint("purpose IN ('support','remediation','validation')", name="purpose"),
        CheckConstraint("media_type IN ('text/plain','text/csv')", name="media_type"),
        Index("ix_evidence_attachments_01", "evidence_id"),
    )
    evidence_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    filename: Mapped[str] = mapped_column(String(160))
    media_type: Mapped[str] = mapped_column(String(64))
    purpose: Mapped[str] = mapped_column(String(16))
    content: Mapped[bytes] = mapped_column(LargeBinary)
    evidence: Mapped[EvidenceRecord] = relationship(
        "EvidenceRecord", viewonly=True, foreign_keys=lambda: [EvidenceAttachment.evidence_id]
    )


class AuditWorkflowEvent(Record, Base):
    __tablename__ = "audit_workflow_events"
    __table_args__ = (
        UniqueConstraint(
            "dataset_id", "engagement_id", "version", name="uq_audit_workflow_events_version"
        ),
        ForeignKeyConstraint(
            ["dataset_id", "engagement_id"],
            ["audit_engagements.dataset_id", "audit_engagements.id"],
            name="fk_audit_workflow_events_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "engagement_id", "finding_id"],
            ["audit_findings.dataset_id", "audit_findings.engagement_id", "audit_findings.id"],
            name="fk_audit_workflow_events_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "finding_id", "task_id"],
            [
                "remediation_actions.dataset_id",
                "remediation_actions.finding_id",
                "remediation_actions.id",
            ],
            name="fk_audit_workflow_events_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_audit_workflow_events_04", ondelete="RESTRICT"
        ),
        CheckConstraint("version > 0", name="version"),
        CheckConstraint("task_id IS NULL OR finding_id IS NOT NULL", name="task_finding"),
        CheckConstraint("length(trim(rationale)) BETWEEN 1 AND 4000", name="rationale"),
        CheckConstraint("jsonb_typeof(changes) = 'object'", name="changes"),
        Index("ix_audit_workflow_events_01", "dataset_id", "engagement_id", "version"),
        Index("ix_audit_workflow_events_02", "dataset_id", "engagement_id", "finding_id"),
        Index("ix_audit_workflow_events_03", "dataset_id", "finding_id", "task_id"),
        Index("ix_audit_workflow_events_04", "actor_id"),
    )
    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    engagement_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    finding_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    task_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    actor_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    version: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(40))
    rationale: Mapped[str] = mapped_column(Text)
    changes: Mapped[dict[str, Any]] = mapped_column(JSONB)
    engagement: Mapped[AuditEngagement] = relationship(
        "AuditEngagement",
        viewonly=True,
        foreign_keys=lambda: [AuditWorkflowEvent.dataset_id, AuditWorkflowEvent.engagement_id],
    )
    finding: Mapped[AuditFinding | None] = relationship(
        "AuditFinding",
        viewonly=True,
        foreign_keys=lambda: [
            AuditWorkflowEvent.dataset_id,
            AuditWorkflowEvent.engagement_id,
            AuditWorkflowEvent.finding_id,
        ],
    )
    task: Mapped[RemediationAction | None] = relationship(
        "RemediationAction",
        viewonly=True,
        foreign_keys=lambda: [
            AuditWorkflowEvent.dataset_id,
            AuditWorkflowEvent.finding_id,
            AuditWorkflowEvent.task_id,
        ],
    )
    actor: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [AuditWorkflowEvent.actor_id]
    )
