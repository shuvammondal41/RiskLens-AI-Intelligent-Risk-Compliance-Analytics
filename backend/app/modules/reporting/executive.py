"""Read-only, snapshot-scoped executive analytics. Monetary values stay Decimal strings."""

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import RunStatus
from app.modules.findings.models import AuditEngagement, AuditFinding, RemediationAction
from app.modules.findings.workflow.service import visible_engagements
from app.modules.governance.models import IngestionUpload, QualityValidationRun
from app.modules.identity.models import Department
from app.modules.intelligence.models import ModelEvaluation
from app.modules.p2p.models import Invoice
from app.modules.risk.controls.access import Actor
from app.modules.risk.models import (
    ControlExecutionRun,
    ControlViolation,
    RiskAssessment,
    RiskRegister,
)
from app.modules.system.models import DatasetGenerationRun


def ratio(numerator: int, denominator: int) -> str | None:
    return format(Decimal(numerator) * 100 / Decimal(denominator), ".2f") if denominator else None


def currency_totals(rows: list[tuple[str, Decimal]]) -> dict[str, str]:
    totals: dict[str, Decimal] = defaultdict(Decimal)
    for currency, amount in rows:
        totals[currency] += amount
    return {key: format(value, "f") for key, value in sorted(totals.items())}


def executive(
    session: Session,
    actor: Actor,
    dataset_id: UUID,
    start: date,
    end: date,
    department_id: UUID | None,
) -> dict[str, Any]:
    if start > end or (end - start).days > 1096 or end > datetime.now(UTC).date():
        raise HTTPException(422, "Ordered nonfuture range of at most 1096 days required")
    if actor.department_id and department_id not in (None, actor.department_id):
        raise HTTPException(403, "Department unavailable")
    department_id = actor.department_id or department_id
    if department_id and session.get(Department, department_id) is None:
        raise HTTPException(404, "Department unavailable")
    ready = session.scalar(
        select(DatasetGenerationRun.id).where(
            DatasetGenerationRun.id == dataset_id, DatasetGenerationRun.status == "ready"
        )
    )
    if ready is None:
        raise HTTPException(404, "Dataset unavailable")
    # A viewer needs an actual departmental risk in the selected snapshot.
    if actor.role == "viewer" and not session.scalar(
        select(RiskRegister.id)
        .where(RiskRegister.dataset_id == dataset_id, RiskRegister.department_id == department_id)
        .limit(1)
    ):
        raise HTTPException(404, "Dataset unavailable")

    invoice_filter = [
        Invoice.dataset_id == dataset_id,
        Invoice.invoice_date >= start,
        Invoice.invoice_date <= end,
        Invoice.status == "posted",
    ]
    if department_id:
        invoice_filter.append(Invoice.department_id == department_id)
    invoices = select(Invoice.id).where(*invoice_filter).subquery()
    # Invoice headers are the financial transaction unit. Related P2P rows never multiply them.
    volume = session.scalar(select(func.count()).select_from(invoices)) or 0
    by_currency = session.execute(
        select(Invoice.currency, func.sum(Invoice.gross_amount))
        .where(*invoice_filter)
        .group_by(Invoice.currency)
    ).all()
    money = currency_totals([(c, a) for c, a in by_currency])
    monthly = session.execute(
        select(
            func.to_char(Invoice.invoice_date, "YYYY-MM"),
            func.count(),
            Invoice.currency,
            func.sum(Invoice.gross_amount),
        )
        .where(*invoice_filter)
        .group_by(func.to_char(Invoice.invoice_date, "YYYY-MM"), Invoice.currency)
        .order_by(func.to_char(Invoice.invoice_date, "YYYY-MM"), Invoice.currency)
    ).all()
    transaction_trend = [
        {"month": m, "currency": c, "count": n, "value": format(a, "f")} for m, n, c, a in monthly
    ]

    # One succeeded execution per control definition in the selected scope and window.
    cutoff = datetime.combine(end + timedelta(days=1), time.min, UTC)
    beginning = datetime.combine(start, time.min, UTC)
    run_query = select(ControlExecutionRun).where(
        ControlExecutionRun.dataset_id == dataset_id,
        ControlExecutionRun.status == RunStatus.SUCCEEDED,
        ControlExecutionRun.completed_at >= beginning,
        ControlExecutionRun.completed_at < cutoff,
    )
    run_department = ControlExecutionRun.parameters["scope"]["department_id"].as_string()
    run_query = run_query.where(
        run_department == str(department_id) if department_id else run_department.is_(None)
    )
    runs = session.scalars(
        run_query.order_by(
            ControlExecutionRun.completed_at.desc(), ControlExecutionRun.id.desc()
        ).limit(1001)
    ).all()
    if len(runs) > 1000:
        raise HTTPException(422, "Too many control runs for this range")
    latest: dict[UUID, ControlExecutionRun] = {}
    for run in runs:
        latest.setdefault(run.control_definition_id, run)
    eligible = sum(int(r.summary.get("records_processed", 0)) for r in latest.values())
    failures = sum(int(r.summary.get("exception_count", 0)) for r in latest.values())
    failures = min(failures, eligible)
    failed_invoice_ids: set[UUID] = set()
    high_invoice_ids: set[UUID] = set()
    for row in session.execute(
        select(ControlViolation.invoice_id, ControlViolation.severity).where(
            ControlViolation.run_id.in_([r.id for r in latest.values()]),
            ControlViolation.invoice_id.in_(select(invoices.c.id)),
        )
    ):
        if row.invoice_id:
            failed_invoice_ids.add(row.invoice_id)
            if str(row.severity) in ("high", "critical"):
                high_invoice_ids.add(row.invoice_id)
    flagged = len(failed_invoice_ids)
    high = len(high_invoice_ids)
    exposed = (
        session.execute(
            select(Invoice.currency, func.sum(Invoice.gross_amount))
            .where(Invoice.id.in_(failed_invoice_ids))
            .group_by(Invoice.currency)
        ).all()
        if failed_invoice_ids
        else []
    )
    exposure = currency_totals([(c, a) for c, a in exposed])
    if latest and not failed_invoice_ids:
        exposure = {currency: "0" for currency in money}
    monthly_exposure = (
        session.execute(
            select(
                func.to_char(Invoice.invoice_date, "YYYY-MM"),
                Invoice.currency,
                func.sum(Invoice.gross_amount),
            )
            .where(Invoice.id.in_(failed_invoice_ids))
            .group_by(func.to_char(Invoice.invoice_date, "YYYY-MM"), Invoice.currency)
            .order_by(func.to_char(Invoice.invoice_date, "YYYY-MM"), Invoice.currency)
        ).all()
        if failed_invoice_ids
        else []
    )
    exposure_trend = [
        {"month": m, "currency": c, "value": format(a, "f")} for m, c, a in monthly_exposure
    ]

    risk_filter = [
        RiskRegister.dataset_id == dataset_id,
        RiskRegister.status != "closed",
        RiskRegister.created_at < cutoff,
    ]
    if department_id:
        risk_filter.append(RiskRegister.department_id == department_id)
    risks = session.execute(
        select(
            RiskRegister.id,
            RiskRegister.department_id,
            RiskRegister.category,
            RiskRegister.assessment_stale,
        ).where(*risk_filter)
    ).all()
    risk_ids = [r.id for r in risks]
    assessments = (
        session.scalars(
            select(RiskAssessment)
            .where(RiskAssessment.risk_id.in_(risk_ids), RiskAssessment.assessed_at < cutoff)
            .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
        ).all()
        if risk_ids
        else []
    )
    current: dict[UUID, RiskAssessment] = {}
    for assessment in assessments:
        current.setdefault(assessment.risk_id, assessment)
    categories: dict[str, int] = defaultdict(int)
    departments: dict[UUID, dict[str, Any]] = {}
    severity: dict[str, int] = defaultdict(int)
    residual: list[Decimal] = []
    covered = 0
    critical = 0
    heatmap_cells = {
        (likelihood, impact): {
            "likelihood": likelihood,
            "impact": impact,
            "count": 0,
            "above_appetite": 0,
        }
        for likelihood in range(1, 6)
        for impact in range(1, 6)
    }
    for risk in risks:
        categories[risk.category or "Uncategorized"] += 1
        group = departments.setdefault(risk.department_id, {"count": 0, "critical": 0})
        group["count"] += 1
        latest_assessment = current.get(risk.id)
        if (
            latest_assessment
            and not risk.assessment_stale
            and latest_assessment.residual_score is not None
        ):
            covered += 1
            residual.append(latest_assessment.residual_score)
            cell = heatmap_cells[(latest_assessment.likelihood, latest_assessment.impact)]
            cell["count"] += 1
            if (
                latest_assessment.details
                and latest_assessment.details.get("score", {}).get("within_appetite") is False
            ):
                cell["above_appetite"] += 1
            risk_score = latest_assessment.inherent_score or 0
            band = (
                "critical"
                if risk_score >= 20
                else "high"
                if risk_score >= 15
                else "medium"
                if risk_score >= 5
                else "low"
            )
            severity[band] += 1
            if band == "critical":
                critical += 1
                group["critical"] += 1
        else:
            severity["unassessed"] += 1
    dept_names: dict[UUID, str] = (
        {
            row.id: row.name
            for row in session.execute(
                select(Department.id, Department.name).where(Department.id.in_(departments))
            )
        }
        if departments
        else {}
    )
    comparisons = [
        {"department_id": str(key), "department": dept_names.get(key, "Unknown"), **value}
        for key, value in departments.items()
    ]
    comparisons.sort(key=lambda row: (-row["critical"], -row["count"], row["department"]))

    finding_query = select(AuditFinding).where(
        AuditFinding.dataset_id == dataset_id,
        AuditFinding.created_at >= beginning,
        AuditFinding.created_at < cutoff,
        AuditFinding.engagement_id.in_(
            visible_engagements(actor).with_only_columns(AuditEngagement.id)
        ),
    )
    if department_id:
        finding_query = finding_query.join(
            AuditEngagement, AuditFinding.engagement_id == AuditEngagement.id
        ).where(AuditEngagement.department_id == department_id)
    findings = session.scalars(
        finding_query.order_by(AuditFinding.created_at.desc(), AuditFinding.id.desc()).limit(501)
    ).all()
    if len(findings) > 500:
        raise HTTPException(422, "Too many findings for this range")
    open_findings = [f for f in findings if str(f.status) != "closed"]
    finding_ids = [f.id for f in open_findings]
    overdue_rows = (
        session.execute(
            select(
                RemediationAction.id,
                RemediationAction.finding_id,
                RemediationAction.description,
                RemediationAction.due_date,
            )
            .where(
                RemediationAction.finding_id.in_(finding_ids),
                RemediationAction.due_date < end,
                RemediationAction.status != "completed",
            )
            .order_by(RemediationAction.due_date, RemediationAction.id)
            .limit(101)
        ).all()
        if finding_ids
        else []
    )
    if len(overdue_rows) > 100:
        raise HTTPException(422, "Too many overdue actions for this range")
    recent = [
        {"id": str(f.id), "title": f.title, "severity": str(f.severity), "status": str(f.status)}
        for f in findings[:8]
    ]
    overdue = [
        {
            "id": str(a.id),
            "finding_id": str(a.finding_id),
            "description": a.description,
            "due_date": a.due_date.isoformat(),
        }
        for a in overdue_rows[:8]
    ]

    score = None
    if actor.role != "viewer":
        quality = session.execute(
            select(QualityValidationRun.report)
            .join(IngestionUpload)
            .where(
                IngestionUpload.dataset_id == dataset_id,
                QualityValidationRun.created_at >= beginning,
                QualityValidationRun.created_at < cutoff,
                *([IngestionUpload.department_id == department_id] if department_id else []),
            )
            .order_by(QualityValidationRun.created_at.desc(), QualityValidationRun.id.desc())
            .limit(1)
        ).scalar()
        if quality is not None:
            score = quality.get("score")
    evaluation = (
        session.execute(
            select(ModelEvaluation.metrics)
            .where(
                ModelEvaluation.dataset_id == dataset_id,
                ModelEvaluation.evaluated_at >= beginning,
                ModelEvaluation.evaluated_at < cutoff,
                ModelEvaluation.status.in_(("pass", "warning")),
            )
            .order_by(ModelEvaluation.evaluated_at.desc(), ModelEvaluation.id.desc())
            .limit(1)
        ).scalar()
        if not department_id
        else None
    )
    test_metrics = evaluation.get("model", {}).get("test", {}) if evaluation else {}
    precision = test_metrics.get("precision")
    recall = test_metrics.get("recall")
    metrics = {
        "total_financial_transactions": volume if actor.role != "viewer" else None,
        "total_transaction_value": money if actor.role != "viewer" else None,
        "flagged_transactions": flagged if actor.role != "viewer" and latest else None,
        "high_risk_transactions": high if actor.role != "viewer" and latest else None,
        "estimated_financial_exposure": exposure if actor.role != "viewer" and latest else None,
        "control_pass_rate": ratio(eligible - failures, eligible)
        if actor.role != "viewer"
        else None,
        "control_failure_rate": ratio(failures, eligible) if actor.role != "viewer" else None,
        "open_audit_findings": len(open_findings) if actor.role != "viewer" else None,
        "overdue_remediation_actions": len(overdue_rows) if actor.role != "viewer" else None,
        "average_residual_risk_score": format(sum(residual) / len(residual), ".4f")
        if residual
        else None,
        "critical_risks": critical,
        "data_quality_score": score,
        "model_precision": precision,
        "model_recall": recall,
        "compliance_assessment_coverage": ratio(covered, len(risks)),
    }
    return {
        "dataset_id": str(dataset_id),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "department_id": str(department_id) if department_id else None,
        "metrics": metrics,
        "transaction_trend": transaction_trend if actor.role != "viewer" else [],
        "heatmap": {
            "basis": "inherent_likelihood_and_max_impact",
            "cells": list(heatmap_cells.values()),
            "open_risks": len(risks),
            "unscored_or_stale": len(risks) - covered,
            "legacy_without_history": 0,
        },
        "departments": [
            {"id": str(key), "name": dept_names.get(key, "Unknown")} for key in departments
        ],
        "severity_distribution": dict(severity),
        "department_comparison": comparisons,
        "control_effectiveness": {"passed": eligible - failures, "failed": failures}
        if eligible and actor.role != "viewer"
        else None,
        "risk_categories": dict(categories),
        "recent_findings": recent if actor.role != "viewer" else [],
        "overdue_remediation": overdue if actor.role != "viewer" else [],
        "model_performance": {"precision": precision, "recall": recall},
        "exposure_trend": exposure_trend if actor.role != "viewer" and latest else [],
    }
