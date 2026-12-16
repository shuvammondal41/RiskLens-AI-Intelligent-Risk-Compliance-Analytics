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
from app.core.enums import RiskStatus, RunStatus, Severity
from app.core.model import Record, sql_enum

if TYPE_CHECKING:
    from app.modules.identity.models import Department, User
    from app.modules.p2p.models import ExpenseClaim, Invoice, Payment, PurchaseOrder, Vendor
    from app.modules.system.models import DatasetGenerationRun


class ControlDefinition(Record, Base):
    """Immutable versioned control policy definitions."""

    __tablename__ = "control_definitions"
    __table_args__ = (
        UniqueConstraint("code", "version", name="uq_control_definitions_01"),
        CheckConstraint("version > 0", name="version_positive"),
    )

    code: Mapped[str] = mapped_column(String(20))
    version: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    parameters: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), default=dict
    )
    severity: Mapped[Severity] = mapped_column(sql_enum(Severity, "severity"))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"), default=True)


class ControlExecutionRun(Record, Base):
    """Snapshot-scoped execution of one exact control-definition version."""

    __tablename__ = "control_execution_runs"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_control_execution_runs_01"),
        UniqueConstraint("fingerprint", name="uq_control_execution_runs_fingerprint"),
        UniqueConstraint("requested_by_id", "idempotency_key", name="uq_control_execution_runs_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_control_execution_runs_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["requested_by_id"],
            ["users.id"],
            name="fk_control_execution_runs_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["control_definition_id"],
            ["control_definitions.id"],
            name="fk_control_execution_runs_03",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "completed_at IS NULL OR (started_at IS NOT NULL AND completed_at >= started_at)",
            name="time_order",
        ),
        Index("ix_control_runs_dashboard", "dataset_id", "completed_at"),
        Index("ix_control_execution_runs_01", "dataset_id"),
        Index("ix_control_execution_runs_02", "requested_by_id"),
        Index("ix_control_execution_runs_03", "control_definition_id"),
    )

    fingerprint: Mapped[str | None] = mapped_column(String(64))
    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    control_definition_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    requested_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    status: Mapped[RunStatus] = mapped_column(
        sql_enum(RunStatus, "status"), server_default=text("'queued'"), default=RunStatus.QUEUED
    )
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    parameters: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), default=dict
    )
    idempotency_key: Mapped[str] = mapped_column(String(160))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summary: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), default=dict
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [ControlExecutionRun.dataset_id]
    )
    requested_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [ControlExecutionRun.requested_by_id]
    )
    control_definition: Mapped[ControlDefinition] = relationship(
        "ControlDefinition",
        viewonly=True,
        foreign_keys=lambda: [ControlExecutionRun.control_definition_id],
    )


class ControlViolation(Record, Base):
    """Failed-control evidence, not all pass/eligibility results."""

    __tablename__ = "control_violations"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_control_violations_01"),
        UniqueConstraint("dataset_id", "run_id", "result_key", name="uq_control_violations_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_control_violations_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "run_id"],
            ["control_execution_runs.dataset_id", "control_execution_runs.id"],
            name="fk_control_violations_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "vendor_id"],
            ["vendors.dataset_id", "vendors.id"],
            name="fk_control_violations_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "purchase_order_id"],
            ["purchase_orders.dataset_id", "purchase_orders.id"],
            name="fk_control_violations_04",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "invoice_id"],
            ["invoices.dataset_id", "invoices.id"],
            name="fk_control_violations_05",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "payment_id"],
            ["payments.dataset_id", "payments.id"],
            name="fk_control_violations_06",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "expense_claim_id"],
            ["expense_claims.dataset_id", "expense_claims.id"],
            name="fk_control_violations_07",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "num_nonnulls(vendor_id, purchase_order_id, invoice_id, payment_id, "
            "expense_claim_id) = 1",
            name="one_target",
        ),
        Index("ix_control_violations_01", "dataset_id"),
        Index("ix_control_violations_02", "dataset_id", "run_id"),
        Index("ix_control_violations_03", "dataset_id", "vendor_id"),
        Index("ix_control_violations_04", "dataset_id", "purchase_order_id"),
        Index("ix_control_violations_05", "dataset_id", "invoice_id"),
        Index("ix_control_violations_06", "dataset_id", "payment_id"),
        Index("ix_control_violations_07", "dataset_id", "expense_claim_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    vendor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    purchase_order_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    invoice_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    payment_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    expense_claim_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    result_key: Mapped[str] = mapped_column(String(160))
    severity: Mapped[Severity] = mapped_column(sql_enum(Severity, "severity"))
    description: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), default=dict
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [ControlViolation.dataset_id]
    )
    run: Mapped[ControlExecutionRun] = relationship(
        "ControlExecutionRun",
        viewonly=True,
        foreign_keys=lambda: [ControlViolation.dataset_id, ControlViolation.run_id],
    )
    vendor: Mapped[Vendor | None] = relationship(
        "Vendor",
        viewonly=True,
        foreign_keys=lambda: [ControlViolation.dataset_id, ControlViolation.vendor_id],
    )
    purchase_order: Mapped[PurchaseOrder | None] = relationship(
        "PurchaseOrder",
        viewonly=True,
        foreign_keys=lambda: [ControlViolation.dataset_id, ControlViolation.purchase_order_id],
    )
    invoice: Mapped[Invoice | None] = relationship(
        "Invoice",
        viewonly=True,
        foreign_keys=lambda: [ControlViolation.dataset_id, ControlViolation.invoice_id],
    )
    payment: Mapped[Payment | None] = relationship(
        "Payment",
        viewonly=True,
        foreign_keys=lambda: [ControlViolation.dataset_id, ControlViolation.payment_id],
    )
    expense_claim: Mapped[ExpenseClaim | None] = relationship(
        "ExpenseClaim",
        viewonly=True,
        foreign_keys=lambda: [ControlViolation.dataset_id, ControlViolation.expense_claim_id],
    )


class RiskRegister(Record, Base):
    """Identified risks for a snapshot/business unit."""

    __tablename__ = "risk_register"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_risk_register_01"),
        UniqueConstraint("dataset_id", "code", name="uq_risk_register_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_risk_register_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["department_id"], ["departments.id"], name="fk_risk_register_02", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name="fk_risk_register_03", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["policy_id"], ["risk_policies.id"], name="fk_risk_register_04", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["created_by_id"], ["users.id"], name="fk_risk_register_05", ondelete="RESTRICT"
        ),
        CheckConstraint("lock_version > 0", name="lock_version"),
        CheckConstraint(
            "appetite_limit IS NULL OR appetite_limit BETWEEN 0 AND 25", name="appetite_limit"
        ),
        Index("ix_risk_register_04", "policy_id"),
        Index("ix_risk_register_05", "created_by_id"),
        Index("ix_risk_register_06", "department_id", "review_date"),
        Index("ix_risk_register_01", "dataset_id"),
        Index("ix_risk_register_02", "department_id"),
        Index("ix_risk_register_03", "owner_id"),
    )

    policy_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    created_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    category: Mapped[str | None] = mapped_column(String(40))
    business_process: Mapped[str | None] = mapped_column(String(160))
    root_cause: Mapped[str | None] = mapped_column(Text)
    mitigation_strategy: Mapped[str | None] = mapped_column(Text)
    review_date: Mapped[date | None] = mapped_column(Date)
    appetite_limit: Mapped[Decimal | None] = mapped_column(Numeric(8, 4, asdecimal=True))
    lock_version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    assessment_stale: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true")
    )
    escalated: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    policy: Mapped[RiskPolicy | None] = relationship(
        "RiskPolicy", viewonly=True, foreign_keys=lambda: [RiskRegister.policy_id]
    )
    created_by: Mapped[User | None] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [RiskRegister.created_by_id]
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    code: Mapped[str] = mapped_column(String(40))
    department_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    owner_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[RiskStatus] = mapped_column(
        sql_enum(RiskStatus, "status"), server_default=text("'open'"), default=RiskStatus.OPEN
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [RiskRegister.dataset_id]
    )
    department: Mapped[Department] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [RiskRegister.department_id]
    )
    owner: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [RiskRegister.owner_id]
    )


class RiskAssessment(Record, Base):
    """Time-stamped human risk judgments with explicit scales."""

    __tablename__ = "risk_assessments"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_risk_assessments_01"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_risk_assessments_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "risk_id"],
            ["risk_register.dataset_id", "risk_register.id"],
            name="fk_risk_assessments_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["assessed_by_id"], ["users.id"], name="fk_risk_assessments_03", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["policy_id"], ["risk_policies.id"], name="fk_risk_assessments_04", ondelete="RESTRICT"
        ),
        UniqueConstraint("dataset_id", "risk_id", "id", name="uq_risk_assessments_02"),
        UniqueConstraint(
            "dataset_id", "risk_id", "register_version", name="uq_risk_assessments_03"
        ),
        CheckConstraint(
            "register_version IS NULL OR register_version > 0", name="register_version"
        ),
        CheckConstraint(
            "(details IS NULL AND policy_id IS NULL AND register_version IS NULL AND "
            "financial_impact IS NULL AND operational_impact IS NULL AND effectiveness IS "
            "NULL AND inherent_score IS NULL AND residual_score IS NULL) OR "
            "(jsonb_typeof(details) = 'object' AND policy_id IS NOT NULL AND "
            "register_version IS NOT NULL AND financial_impact IS NOT NULL AND "
            "operational_impact IS NOT NULL AND effectiveness IS NOT NULL AND "
            "inherent_score IS NOT NULL AND residual_score IS NOT NULL)",
            name="scoring_bundle",
        ),
        CheckConstraint(
            "details IS NULL OR (financial_impact BETWEEN 1 AND 5 AND operational_impact "
            "BETWEEN 1 AND 5 AND impact = greatest(financial_impact, operational_impact) "
            "AND effectiveness BETWEEN 0 AND 1 AND inherent_score = likelihood * impact AND"
            " residual_score = inherent_score * (1 - effectiveness) AND residual_score "
            "BETWEEN 0 AND 25 AND (exposure_amount IS NULL OR exposure_amount >= 0))",
            name="illustrative_score",
        ),
        Index("ix_risk_assessments_05", "policy_id"),
        CheckConstraint("likelihood BETWEEN 1 AND 5", name="likelihood_scale"),
        CheckConstraint("impact BETWEEN 1 AND 5", name="impact_scale"),
        CheckConstraint(
            "(residual_likelihood IS NULL AND residual_impact IS NULL) OR "
            "(residual_likelihood IS NOT NULL AND residual_impact IS NOT NULL AND "
            "residual_likelihood BETWEEN 1 AND 5 AND residual_impact BETWEEN 1 AND "
            "5)",
            name="residual_scale",
        ),
        CheckConstraint("(exposure_amount IS NULL) = (currency IS NULL)", name="exposure_currency"),
        CheckConstraint(
            "exposure_amount > '-Infinity'::numeric AND exposure_amount < 'Infinity'::numeric",
            name="finite_exposure_amount",
        ),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_iso"),
        Index("ix_risk_assessments_01", "dataset_id"),
        Index("ix_risk_assessments_02", "dataset_id", "risk_id"),
        Index("ix_risk_assessments_03", "assessed_by_id"),
        Index("ix_risk_assessments_04", "dataset_id", "risk_id", "assessed_at"),
    )

    policy_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    register_version: Mapped[int | None] = mapped_column(Integer)
    financial_impact: Mapped[int | None] = mapped_column(SmallInteger)
    operational_impact: Mapped[int | None] = mapped_column(SmallInteger)
    effectiveness: Mapped[Decimal | None] = mapped_column(Numeric(5, 4, asdecimal=True))
    inherent_score: Mapped[int | None] = mapped_column(SmallInteger)
    residual_score: Mapped[Decimal | None] = mapped_column(Numeric(8, 4, asdecimal=True))
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    policy: Mapped[RiskPolicy | None] = relationship(
        "RiskPolicy", viewonly=True, foreign_keys=lambda: [RiskAssessment.policy_id]
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    risk_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    assessed_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    likelihood: Mapped[int] = mapped_column(SmallInteger)
    impact: Mapped[int] = mapped_column(SmallInteger)
    residual_likelihood: Mapped[int | None] = mapped_column(SmallInteger)
    residual_impact: Mapped[int | None] = mapped_column(SmallInteger)
    exposure_amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 4, asdecimal=True))
    currency: Mapped[str | None] = mapped_column(String(3))
    rationale: Mapped[str] = mapped_column(Text)

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [RiskAssessment.dataset_id]
    )
    risk: Mapped[RiskRegister] = relationship(
        "RiskRegister",
        viewonly=True,
        foreign_keys=lambda: [RiskAssessment.dataset_id, RiskAssessment.risk_id],
    )
    assessed_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [RiskAssessment.assessed_by_id]
    )


class RiskControlMapping(Record, Base):
    """Explicit many-to-many risk/control-version coverage."""

    __tablename__ = "risk_control_mappings"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_risk_control_mappings_01"),
        UniqueConstraint(
            "dataset_id", "risk_id", "control_definition_id", name="uq_risk_control_mappings_02"
        ),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_risk_control_mappings_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "risk_id"],
            ["risk_register.dataset_id", "risk_register.id"],
            name="fk_risk_control_mappings_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["control_definition_id"],
            ["control_definitions.id"],
            name="fk_risk_control_mappings_03",
            ondelete="RESTRICT",
        ),
        Index("ix_risk_control_mappings_01", "dataset_id"),
        Index("ix_risk_control_mappings_02", "dataset_id", "risk_id"),
        Index("ix_risk_control_mappings_03", "control_definition_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    risk_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    control_definition_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    rationale: Mapped[str] = mapped_column(Text)

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [RiskControlMapping.dataset_id]
    )
    risk: Mapped[RiskRegister] = relationship(
        "RiskRegister",
        viewonly=True,
        foreign_keys=lambda: [RiskControlMapping.dataset_id, RiskControlMapping.risk_id],
    )
    control_definition: Mapped[ControlDefinition] = relationship(
        "ControlDefinition",
        viewonly=True,
        foreign_keys=lambda: [RiskControlMapping.control_definition_id],
    )


class ControlExceptionReview(Record, Base):
    """Append-only reviewer disposition; source evidence remains unchanged."""

    __tablename__ = "control_exception_reviews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id", "violation_id"],
            ["control_violations.dataset_id", "control_violations.id"],
            name="fk_control_reviews_violation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["reviewer_id"], ["users.id"], name="fk_control_reviews_reviewer", ondelete="RESTRICT"
        ),
        CheckConstraint(
            "decision IN ('confirmed', 'dismissed', 'needs_information')", name="decision"
        ),
        CheckConstraint("length(trim(rationale)) BETWEEN 1 AND 2000", name="rationale"),
        Index("ix_control_reviews_violation", "dataset_id", "violation_id", "created_at"),
        Index("ix_control_reviews_reviewer", "reviewer_id"),
    )
    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    violation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    reviewer_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    decision: Mapped[str] = mapped_column(String(30))
    rationale: Mapped[str] = mapped_column(Text)

    violation: Mapped[ControlViolation] = relationship(
        "ControlViolation",
        viewonly=True,
        foreign_keys=lambda: [
            ControlExceptionReview.dataset_id,
            ControlExceptionReview.violation_id,
        ],
    )
    reviewer: Mapped[User] = relationship(
        "User",
        viewonly=True,
        foreign_keys=lambda: [ControlExceptionReview.reviewer_id],
    )


class RiskPolicy(Record, Base):
    """Immutable illustrative scale/category/appetite configuration."""

    __tablename__ = "risk_policies"
    __table_args__ = (
        UniqueConstraint("version", name="uq_risk_policies_version"),
        ForeignKeyConstraint(
            ["created_by_id"], ["users.id"], name="fk_risk_policies_01", ondelete="RESTRICT"
        ),
        CheckConstraint("version > 0", name="version"),
        CheckConstraint("jsonb_typeof(configuration) = 'object'", name="configuration"),
        Index("ix_risk_policies_01", "created_by_id"),
    )
    version: Mapped[int] = mapped_column(Integer)
    created_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    configuration: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [RiskPolicy.created_by_id]
    )


class RiskChangeEvent(Record, Base):
    """Append-only register mutations and independent assessment decisions."""

    __tablename__ = "risk_change_events"
    __table_args__ = (
        UniqueConstraint("dataset_id", "risk_id", "version", name="uq_risk_change_events_version"),
        ForeignKeyConstraint(
            ["dataset_id", "risk_id"],
            ["risk_register.dataset_id", "risk_register.id"],
            name="fk_risk_change_events_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_risk_change_events_02", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["dataset_id", "risk_id", "assessment_id"],
            ["risk_assessments.dataset_id", "risk_assessments.risk_id", "risk_assessments.id"],
            name="fk_risk_change_events_03",
            ondelete="RESTRICT",
        ),
        CheckConstraint("version > 0", name="version"),
        CheckConstraint(
            "action IN "
            "('create','edit','assess','review','accept','escalate','mitigate','close','reopen','link_control','link_evidence')",
            name="action",
        ),
        CheckConstraint("length(trim(rationale)) BETWEEN 1 AND 4000", name="rationale"),
        CheckConstraint(
            "jsonb_typeof(before_state) = 'object' AND jsonb_typeof(after_state) = 'object'",
            name="states",
        ),
        Index("ix_risk_change_events_01", "dataset_id", "risk_id", "version"),
        Index("ix_risk_change_events_02", "actor_id"),
        Index("ix_risk_change_events_03", "dataset_id", "risk_id", "assessment_id"),
    )
    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    risk_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    actor_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    assessment_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    version: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(30))
    rationale: Mapped[str] = mapped_column(Text)
    before_state: Mapped[dict[str, Any]] = mapped_column(JSONB)
    after_state: Mapped[dict[str, Any]] = mapped_column(JSONB)
    risk: Mapped[RiskRegister] = relationship(
        "RiskRegister",
        viewonly=True,
        foreign_keys=lambda: [RiskChangeEvent.dataset_id, RiskChangeEvent.risk_id],
    )
    actor: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [RiskChangeEvent.actor_id]
    )
    assessment: Mapped[RiskAssessment | None] = relationship(
        "RiskAssessment",
        viewonly=True,
        foreign_keys=lambda: [
            RiskChangeEvent.dataset_id,
            RiskChangeEvent.risk_id,
            RiskChangeEvent.assessment_id,
        ],
    )


class RiskEvidenceLink(Record, Base):
    """Preserved note/control/anomaly/audit evidence; a link never confirms fraud."""

    __tablename__ = "risk_evidence_links"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id", "risk_id"],
            ["risk_register.dataset_id", "risk_register.id"],
            name="fk_risk_evidence_links_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["linked_by_id"], ["users.id"], name="fk_risk_evidence_links_02", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["dataset_id", "violation_id"],
            ["control_violations.dataset_id", "control_violations.id"],
            name="fk_risk_evidence_links_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "evidence_id"],
            ["evidence_records.dataset_id", "evidence_records.id"],
            name="fk_risk_evidence_links_04",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "anomaly_run_id"],
            ["anomaly_scoring_runs.dataset_id", "anomaly_scoring_runs.id"],
            name="fk_risk_evidence_links_05",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "invoice_id"],
            ["invoices.dataset_id", "invoices.id"],
            name="fk_risk_evidence_links_06",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(kind = 'note' AND violation_id IS NULL AND evidence_id IS NULL AND "
            "anomaly_run_id IS NULL AND invoice_id IS NULL) OR (kind = 'control' AND "
            "violation_id IS NOT NULL AND evidence_id IS NULL AND anomaly_run_id IS NULL "
            "AND invoice_id IS NULL) OR (kind = 'audit' AND evidence_id IS NOT NULL AND "
            "violation_id IS NULL AND anomaly_run_id IS NULL AND invoice_id IS NULL) OR "
            "(kind = 'anomaly' AND anomaly_run_id IS NOT NULL AND invoice_id IS NOT NULL "
            "AND violation_id IS NULL AND evidence_id IS NULL)",
            name="target",
        ),
        CheckConstraint("checksum ~ '^[0-9a-f]{64}$'", name="checksum"),
        CheckConstraint("jsonb_typeof(snapshot) = 'object'", name="snapshot"),
        CheckConstraint("length(trim(description)) BETWEEN 1 AND 4000", name="description"),
        Index("ix_risk_evidence_links_01", "dataset_id", "risk_id"),
        Index("ix_risk_evidence_links_02", "linked_by_id"),
        Index("ix_risk_evidence_links_03", "dataset_id", "violation_id"),
        Index("ix_risk_evidence_links_04", "dataset_id", "evidence_id"),
        Index("ix_risk_evidence_links_05", "dataset_id", "anomaly_run_id"),
        Index("ix_risk_evidence_links_06", "dataset_id", "invoice_id"),
    )
    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    risk_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    linked_by_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    violation_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    evidence_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    anomaly_run_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    invoice_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    kind: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(Text)
    checksum: Mapped[str] = mapped_column(String(64))
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)
    risk: Mapped[RiskRegister] = relationship(
        "RiskRegister",
        viewonly=True,
        foreign_keys=lambda: [RiskEvidenceLink.dataset_id, RiskEvidenceLink.risk_id],
    )
    linked_by: Mapped[User] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [RiskEvidenceLink.linked_by_id]
    )
    violation: Mapped[ControlViolation | None] = relationship(
        "ControlViolation",
        viewonly=True,
        foreign_keys=lambda: [RiskEvidenceLink.dataset_id, RiskEvidenceLink.violation_id],
    )
    evidence: Mapped[Any] = relationship(
        "EvidenceRecord",
        viewonly=True,
        foreign_keys=lambda: [RiskEvidenceLink.dataset_id, RiskEvidenceLink.evidence_id],
    )
    anomaly_run: Mapped[Any] = relationship(
        "AnomalyScoringRun",
        viewonly=True,
        foreign_keys=lambda: [RiskEvidenceLink.dataset_id, RiskEvidenceLink.anomaly_run_id],
    )
    invoice: Mapped[Invoice | None] = relationship(
        "Invoice",
        viewonly=True,
        foreign_keys=lambda: [RiskEvidenceLink.dataset_id, RiskEvidenceLink.invoice_id],
    )
