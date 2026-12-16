# ruff: noqa: E501
"""Bounded, scoped source extracts and engagement reports."""

from collections import defaultdict
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.findings.models import (
    AuditEngagement,
    AuditFinding,
    EvidenceRecord,
    ManagementResponse,
    RemediationAction,
)
from app.modules.findings.workflow.service import (
    visible_engagements,
    visible_findings,
    visible_tasks,
)
from app.modules.governance.models import IngestionUpload, QualityValidationRun
from app.modules.intelligence.models import ModelEvaluation, ModelVersion
from app.modules.model_governance.models import ModelGovernance
from app.modules.p2p.models import Invoice
from app.modules.risk.controls.access import Actor
from app.modules.risk.models import (
    ControlDefinition,
    ControlExecutionRun,
    ControlViolation,
    RiskAssessment,
    RiskRegister,
)
from app.modules.system.models import DatasetGenerationRun

MAX_ROWS = 10_000


def assert_dataset(session: Session, dataset_id: UUID) -> None:
    if (
        session.scalar(
            select(DatasetGenerationRun.id).where(
                DatasetGenerationRun.id == dataset_id, DatasetGenerationRun.status == "ready"
            )
        )
        is None
    ):
        raise HTTPException(404, "Dataset unavailable")


def extract(
    session: Session, actor: Actor, dataset_id: UUID, kind: str, offset: int = 0
) -> tuple[list[str], list[list[object]]]:
    """Each query is row-grain stable. Never include raw uploads, private JSON or bank fields."""
    assert_dataset(session, dataset_id)
    dep = actor.department_id
    query: Any
    order: Any
    if kind == "transactions":
        query = select(
            Invoice.id,
            Invoice.invoice_number,
            Invoice.department_id,
            Invoice.vendor_id,
            Invoice.invoice_date,
            Invoice.gross_amount,
            Invoice.currency,
            Invoice.status,
        ).where(Invoice.dataset_id == dataset_id)
        if dep:
            query = query.where(Invoice.department_id == dep)
        columns = [
            "invoice_id",
            "invoice_number",
            "department_id",
            "vendor_id",
            "invoice_date",
            "gross_amount",
            "currency",
            "status",
        ]
        order = (Invoice.invoice_date, Invoice.id)
    elif kind == "control_results":
        query = (
            select(
                ControlExecutionRun.id,
                ControlDefinition.code,
                ControlDefinition.version,
                ControlExecutionRun.parameters["scope"]["department_id"].as_string(),
                ControlExecutionRun.as_of,
                ControlExecutionRun.status,
                ControlExecutionRun.summary["records_processed"].as_string(),
                ControlExecutionRun.summary["exception_count"].as_string(),
            )
            .join(
                ControlDefinition, ControlDefinition.id == ControlExecutionRun.control_definition_id
            )
            .where(ControlExecutionRun.dataset_id == dataset_id)
        )
        if dep:
            query = query.where(
                ControlExecutionRun.parameters["scope"]["department_id"].as_string() == str(dep)
            )
        columns = [
            "run_id",
            "control_code",
            "control_version",
            "department_id",
            "as_of_utc",
            "status",
            "records_processed",
            "exception_count",
        ]
        order = (ControlExecutionRun.as_of, ControlExecutionRun.id)
    elif kind == "control_violations":
        query = (
            select(
                ControlViolation.id,
                ControlViolation.run_id,
                ControlViolation.invoice_id,
                ControlViolation.severity,
                ControlViolation.description,
            )
            .join(ControlExecutionRun, ControlExecutionRun.id == ControlViolation.run_id)
            .where(ControlViolation.dataset_id == dataset_id)
        )
        if dep:
            query = query.where(
                ControlExecutionRun.parameters["scope"]["department_id"].as_string() == str(dep)
            )
        columns = ["violation_id", "run_id", "invoice_id", "severity", "description"]
        order = (ControlViolation.created_at, ControlViolation.id)
    elif kind == "risks":
        latest = (
            select(
                RiskAssessment.id.label("assessment_id"),
                RiskAssessment.risk_id,
                RiskAssessment.likelihood,
                RiskAssessment.impact,
                RiskAssessment.inherent_score,
                RiskAssessment.residual_score,
                RiskAssessment.exposure_amount,
                RiskAssessment.currency,
                func.row_number()
                .over(
                    partition_by=RiskAssessment.risk_id,
                    order_by=(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc()),
                )
                .label("rank"),
            )
            .where(RiskAssessment.dataset_id == dataset_id)
            .subquery()
        )
        query = (
            select(
                RiskRegister.id,
                RiskRegister.code,
                RiskRegister.title,
                RiskRegister.department_id,
                RiskRegister.category,
                RiskRegister.status,
                RiskRegister.owner_id,
                RiskRegister.assessment_stale,
                latest.c.assessment_id,
                latest.c.likelihood,
                latest.c.impact,
                latest.c.inherent_score,
                latest.c.residual_score,
                latest.c.exposure_amount,
                latest.c.currency,
            )
            .outerjoin(latest, (latest.c.risk_id == RiskRegister.id) & (latest.c.rank == 1))
            .where(RiskRegister.dataset_id == dataset_id)
        )
        if dep:
            query = query.where(RiskRegister.department_id == dep)
        columns = [
            "risk_id",
            "code",
            "title",
            "department_id",
            "category",
            "status",
            "owner_id",
            "assessment_stale",
            "assessment_id",
            "likelihood",
            "impact",
            "inherent_score",
            "residual_score",
            "recorded_exposure",
            "exposure_currency",
        ]
        order = (RiskRegister.code, RiskRegister.id)
    elif kind in {"audit_findings", "remediation_actions"}:
        if kind == "audit_findings":
            query = select(
                AuditFinding.id,
                AuditFinding.engagement_id,
                AuditFinding.title,
                AuditFinding.severity,
                AuditFinding.status,
                AuditFinding.financial_exposure,
                AuditFinding.exposure_currency,
                AuditFinding.due_date,
            ).where(
                AuditFinding.dataset_id == dataset_id,
                AuditFinding.id.in_(visible_findings(actor).with_only_columns(AuditFinding.id)),
            )
            columns = [
                "finding_id",
                "engagement_id",
                "title",
                "severity",
                "status",
                "estimated_exposure",
                "currency",
                "due_date",
            ]
            order = (AuditFinding.due_date, AuditFinding.id)
        else:
            query = (
                visible_tasks(actor)
                .with_only_columns(
                    RemediationAction.id,
                    RemediationAction.finding_id,
                    RemediationAction.assigned_to_id,
                    RemediationAction.description,
                    RemediationAction.due_date,
                    RemediationAction.status,
                    RemediationAction.verified_at,
                )
                .where(RemediationAction.dataset_id == dataset_id)
            )
            columns = [
                "action_id",
                "finding_id",
                "owner_id",
                "description",
                "due_date",
                "status",
                "verified_at_utc",
            ]
            order = (RemediationAction.due_date, RemediationAction.id)
    elif kind == "model_evaluations":
        query = (
            select(
                ModelEvaluation.id,
                ModelEvaluation.model_version_id,
                ModelEvaluation.evaluated_at,
                ModelEvaluation.status,
                ModelEvaluation.split_checksum,
                ModelEvaluation.metrics,
            )
            .join(
                ModelGovernance,
                ModelGovernance.model_version_id == ModelEvaluation.model_version_id,
            )
            .where(ModelEvaluation.dataset_id == dataset_id)
        )
        if dep:
            query = query.join(
                ModelVersion, ModelVersion.id == ModelEvaluation.model_version_id
            ).where(
                ModelGovernance.department_id == dep,
                ModelVersion.feature_schema["department_ids"] == [str(dep)],
            )
        columns = [
            "evaluation_id",
            "model_version_id",
            "evaluated_at_utc",
            "status",
            "split_checksum",
            "metrics_json",
        ]
        order = (ModelEvaluation.evaluated_at, ModelEvaluation.id)
    elif kind == "data_quality":
        query = (
            select(
                QualityValidationRun.id,
                IngestionUpload.id,
                IngestionUpload.filename,
                QualityValidationRun.report["score"].as_string(),
                QualityValidationRun.report["coverage_percent"].as_string(),
                QualityValidationRun.report["records_validated"].as_string(),
                QualityValidationRun.report["rejected_records"].as_string(),
                QualityValidationRun.report["errors_detected"].as_string(),
            )
            .join(IngestionUpload, IngestionUpload.id == QualityValidationRun.upload_id)
            .where(IngestionUpload.dataset_id == dataset_id)
        )
        if dep:
            query = query.where(IngestionUpload.department_id == dep)
        columns = [
            "validation_id",
            "upload_id",
            "filename",
            "score",
            "coverage_percent",
            "records_validated",
            "rejected_records",
            "errors_detected",
        ]
        order = (QualityValidationRun.created_at, QualityValidationRun.id)
    else:
        raise HTTPException(404, "Export unavailable")
    raw = session.execute(query.order_by(*order).offset(offset).limit(MAX_ROWS)).all()
    import json

    rows = [
        [
            json.dumps(value, sort_keys=True)
            if isinstance(value, dict)
            else format(value, "f")
            if isinstance(value, Decimal)
            else value
            for value in row
        ]
        for row in raw
    ]
    return columns, rows


def report_sections(
    session: Session, actor: Actor, engagement_id: UUID
) -> tuple[str, list[tuple[str, str]]]:
    engagement = session.scalar(
        visible_engagements(actor).where(AuditEngagement.id == engagement_id)
    )
    if engagement is None:
        raise HTTPException(404, "Engagement unavailable")
    assert_dataset(session, engagement.dataset_id)
    findings = session.scalars(
        visible_findings(actor)
        .where(
            AuditFinding.dataset_id == engagement.dataset_id,
            AuditFinding.engagement_id == engagement.id,
        )
        .order_by(AuditFinding.id)
        .limit(1001)
    ).all()
    if len(findings) > 1000:
        raise HTTPException(413, "Report exceeds 1000 findings")
    if actor.role == "analyst" and not findings:
        raise HTTPException(404, "Engagement unavailable")
    finding_ids = [row.id for row in findings]
    responses = (
        session.scalars(
            select(ManagementResponse)
            .where(
                ManagementResponse.dataset_id == engagement.dataset_id,
                ManagementResponse.finding_id.in_(finding_ids),
            )
            .order_by(ManagementResponse.responded_at, ManagementResponse.id)
            .limit(MAX_ROWS + 1)
        ).all()
        if finding_ids
        else []
    )
    actions = (
        session.scalars(
            visible_tasks(actor)
            .where(
                RemediationAction.dataset_id == engagement.dataset_id,
                RemediationAction.finding_id.in_(finding_ids),
            )
            .order_by(RemediationAction.due_date, RemediationAction.id)
            .limit(MAX_ROWS + 1)
        ).all()
        if finding_ids
        else []
    )
    evidence = (
        session.execute(
            select(
                EvidenceRecord.finding_id,
                EvidenceRecord.title,
                EvidenceRecord.id,
                EvidenceRecord.checksum,
            )
            .where(
                EvidenceRecord.dataset_id == engagement.dataset_id,
                EvidenceRecord.finding_id.in_(finding_ids),
            )
            .order_by(EvidenceRecord.id)
            .limit(MAX_ROWS + 1)
        ).all()
        if finding_ids
        else []
    )
    if max(len(responses), len(evidence), len(actions)) > MAX_ROWS:
        raise HTTPException(413, "Too many related records for one report")
    by_response: dict[UUID, list[str]] = defaultdict(list)
    by_action: dict[UUID, list[str]] = defaultdict(list)
    by_evidence: dict[UUID, list[str]] = defaultdict(list)
    for response in responses:
        by_response[response.finding_id].append(
            f"{response.responded_at.date()}: {response.response}"
        )
    for action in actions:
        by_action[action.finding_id].append(
            f"{action.description}; owner {action.assigned_to_id}; due {action.due_date}; status {action.status}; verified {action.verified_at or 'pending'}"
        )
    for item in evidence:
        if item.finding_id is None:
            continue
        by_evidence[item.finding_id].append(
            f"{item.title} [record {item.id}; SHA-256 {item.checksum}]"
        )
    # Invoice totals are calculated from headers once and separated by currency.
    invoice_filters = [
        Invoice.dataset_id == engagement.dataset_id,
        Invoice.invoice_date >= engagement.period_start,
        Invoice.invoice_date <= engagement.period_end,
        Invoice.status == "posted",
    ]
    if engagement.department_id:
        invoice_filters.append(Invoice.department_id == engagement.department_id)
    aggregates = session.execute(
        select(Invoice.currency, func.count(Invoice.id), func.sum(Invoice.gross_amount))
        .where(*invoice_filters)
        .group_by(Invoice.currency)
        .order_by(Invoice.currency)
    ).all()
    totals = {currency: amount for currency, _, amount in aggregates}
    volume = sum(count for _, count, _ in aggregates)
    summary = (
        f"{len(findings)} recorded findings. Source population: {volume} posted invoice headers. Amount by currency: "
        + (
            ", ".join(
                f"{currency} {format(amount, 'f')}" for currency, amount in sorted(totals.items())
            )
            or "no posted invoices"
        )
        + ". Findings and estimated exposures are distinct from confirmed loss."
    )
    run_start = datetime.combine(engagement.period_start, time.min, UTC)
    run_end = datetime.combine(engagement.period_end + timedelta(days=1), time.min, UTC)
    run_query = (
        select(ControlExecutionRun, ControlDefinition.code)
        .join(ControlDefinition, ControlDefinition.id == ControlExecutionRun.control_definition_id)
        .where(
            ControlExecutionRun.dataset_id == engagement.dataset_id,
            ControlExecutionRun.as_of >= run_start,
            ControlExecutionRun.as_of < run_end,
        )
    )
    if engagement.department_id:
        run_query = run_query.where(
            ControlExecutionRun.parameters["scope"]["department_id"].as_string()
            == str(engagement.department_id)
        )
    runs = session.execute(
        run_query.order_by(ControlExecutionRun.as_of, ControlExecutionRun.id).limit(1001)
    ).all()
    if len(runs) > 1000:
        raise HTTPException(413, "Report exceeds 1000 control runs")
    run_summary = (
        "\n".join(
            f"{code} run {run.id}: {run.status}; processed {run.summary.get('records_processed', 'unknown')}; exceptions {run.summary.get('exception_count', 'unknown')}"
            for run, code in runs
        )
        or "No control execution runs recorded in the engagement period"
    )
    if actor.role == "analyst":
        summary = (
            "Limited scope. Only owned or assigned findings and permitted actions appear. "
            + summary
        )
    sections = [
        ("Executive summary", summary),
        (
            "Audit scope",
            f"{engagement.scope}\nPeriod: {engagement.period_start} to {engagement.period_end}; dataset {engagement.dataset_id}; department {engagement.department_id or 'all authorized departments'}.",
        ),
        (
            "Business process description",
            "; ".join(engagement.business_processes or []) or "Not recorded",
        ),
        (
            "Risk assessment methodology",
            "Human risk assessments use the versioned illustrative RiskLens methodology. Severity is the finding author's recorded judgment; estimated exposure is not calibrated expected loss.",
        ),
        (
            "Control testing summary",
            run_summary + ". No blanket effectiveness opinion is inferred from exceptions.",
        ),
    ]
    for finding in findings:
        sections.extend(
            [
                (
                    f"Key finding: {finding.title}",
                    f"{finding.description}\nStatus: {finding.status}; severity: {finding.severity}; criteria: {finding.criteria or 'Not recorded'}",
                ),
                (
                    "Supporting evidence",
                    "\n".join(by_evidence[finding.id]) or "No linked evidence recorded",
                ),
                ("Risk severity", str(finding.severity)),
                (
                    "Estimated financial exposure",
                    f"{finding.exposure_currency} {format(finding.financial_exposure, 'f')} ({finding.exposure_basis or 'basis not recorded'})"
                    if finding.financial_exposure is not None
                    else "Not estimated",
                ),
                ("Root cause analysis", finding.root_cause or "Not recorded"),
                ("Recommendations", finding.recommendation),
                (
                    "Management responses",
                    "\n".join(by_response[finding.id]) or "No response recorded",
                ),
                (
                    "Remediation action plans",
                    "\n".join(by_action[finding.id]) or "No action recorded",
                ),
            ]
        )
    sections.append(
        (
            "Methodology and limitations",
            "This report is generated from the selected ready dataset and current engagement records. Financial totals include posted invoice headers only, once each, within the engagement date and department scope. Different currencies are never combined. Control exceptions, findings and exposure estimates may overlap and must not be summed as losses. Evidence hashes identify stored attachments; they do not establish commercial truth. Unrecorded fields are disclosed above.",
        )
    )
    return engagement.title, sections
