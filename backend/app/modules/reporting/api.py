# ruff: noqa: E501
"""Scoped navigation and list projections. No source payloads, bank data or log metadata."""

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
)
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.database import get_session
from app.core.enums import AccessRole, AuditOutcome, DatasetStatus
from app.modules.findings.models import AuditFinding, RemediationAction
from app.modules.findings.workflow.domain import overdue
from app.modules.findings.workflow.service import visible_tasks
from app.modules.intelligence.models import AnomalyScoringRun
from app.modules.p2p.models import (
    ApprovalRecord,
    Invoice,
    Payment,
    PaymentAllocation,
    PurchaseOrder,
    Vendor,
)
from app.modules.reporting import snapshots
from app.modules.reporting.downloads import extract, report_sections
from app.modules.reporting.executive import executive as executive_report
from app.modules.reporting.executive import visible_datasets
from app.modules.reporting.files import csv_bytes, pdf_bytes, xlsx_bytes
from app.modules.risk.controls.access import Actor, principal
from app.modules.risk.erm.reports import trend_report
from app.modules.risk.models import ControlExecutionRun, ControlViolation
from app.modules.system.models import AuditLog, DatasetGenerationRun

router = APIRouter(prefix="/api/v1", tags=["workspace reports"])
SESSION = Depends(get_session)
PRINCIPAL = Depends(principal)
LIMIT = Query(50, ge=1, le=100)
OFFSET = Query(0, ge=0, le=1_000_000)


@router.get("/reports/executive")
def executive_dashboard(
    dataset_id: UUID,
    start: date,
    end: date,
    department_id: UUID | None = None,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> dict[str, Any]:
    return executive_report(session, actor, dataset_id, start, end, department_id)


@router.get("/reports/indicators")
def risk_indicators(
    dataset_id: UUID,
    start: date,
    end: date,
    currency: str = Query(pattern="^[A-Z]{3}$"),
    department_id: UUID | None = None,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> dict[str, Any]:
    from app.modules.reporting.indicators import calculate

    return calculate(session, actor, dataset_id, start, end, currency, department_id)


@router.get("/reports/datasets")
def datasets(
    actor: Actor = PRINCIPAL, session: Session = SESSION, limit: int = LIMIT, offset: int = OFFSET
) -> list[dict[str, UUID | str | int]]:
    """Expose only ready reporting scopes, without manifests, counts or generator settings."""
    run = DatasetGenerationRun
    query = visible_datasets(actor).add_columns(run.reporting_start, run.reporting_end)
    rows = session.execute(
        query.order_by(run.completed_at.desc(), run.id).offset(offset).limit(limit)
    )
    return [
        {
            "id": row.id,
            "name": row.name,
            "version": row.version,
            "reporting_start": row.reporting_start.isoformat(),
            "reporting_end": row.reporting_end.isoformat(),
        }
        for row in rows
    ]


@router.get("/reports/risk-trends/export")
def export_trends(
    request: Request,
    dataset_id: UUID,
    start: datetime,
    end: datetime,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> dict[str, Any]:
    """Release the scoped aggregate only after recording the export decision."""
    allowed = session.scalar(visible_datasets(actor).where(DatasetGenerationRun.id == dataset_id))
    report = trend_report(session, actor, dataset_id, start, end) if allowed else None
    session.add(
        AuditLog(
            actor_id=actor.id,
            actor_role=AccessRole(actor.role),
            action="reports.risk_trends.export",
            object_type="risk_trends",
            object_id=dataset_id,
            dataset_id=dataset_id if allowed else None,
            request_id=UUID(request.state.request_id),
            outcome=AuditOutcome.SUCCESS if allowed else AuditOutcome.DENIED,
            safe_metadata={
                "start": start.isoformat(),
                "end": end.isoformat(),
                "department_id": str(actor.department_id) if actor.department_id else None,
            },
        )
    )
    session.commit()
    if report is None:
        raise HTTPException(404, "Report unavailable")
    return report


def ready(dataset_id: UUID) -> Select[tuple[UUID]]:
    return select(DatasetGenerationRun.id).where(
        DatasetGenerationRun.id == dataset_id, DatasetGenerationRun.status == DatasetStatus.READY
    )


@router.get("/transactions")
def transactions(
    dataset_id: UUID,
    envelope: bool = False,
    search: str | None = Query(default=None, min_length=1, max_length=120),
    status: str | None = Query(default=None, pattern="^(draft|posted|void)$"),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
    limit: int = LIMIT,
    offset: int = OFFSET,
) -> list[dict[str, Any]] | dict[str, Any]:
    # Sort narrow keys first. Fetch details and vendor names for the selected page only.
    keys = select(Invoice.id).where(Invoice.dataset_id.in_(ready(dataset_id)))
    if actor.department_id:
        keys = keys.where(Invoice.department_id == actor.department_id)
    if search:
        keys = keys.join(Invoice.vendor).where(
            or_(
                Invoice.invoice_number.icontains(search, autoescape=True),
                Vendor.name.icontains(search, autoescape=True),
            )
        )
    if status:
        keys = keys.where(Invoice.status == status)
    order = (Invoice.invoice_date.desc(), Invoice.id)
    page = keys.order_by(*order).offset(offset).limit(limit).subquery()
    rows = session.execute(
        select(Invoice, Vendor.name)
        .join(Invoice.vendor)
        .join(page, page.c.id == Invoice.id)
        .order_by(*order)
    )
    items = [
        {
            "id": invoice.id,
            "invoice_number": invoice.invoice_number,
            "vendor": name,
            "invoice_date": invoice.invoice_date,
            "due_date": invoice.due_date,
            "gross_amount": format(invoice.gross_amount, "f"),
            "currency": invoice.currency,
            "status": invoice.status,
        }
        for invoice, name in rows
    ]
    if envelope:
        total = session.scalar(select(func.count()).select_from(keys.subquery()))
        return dict(items=items, total=total, limit=limit, offset=offset)
    return items


@router.get("/transactions/{invoice_id}")
def transaction_detail(
    invoice_id: UUID,
    dataset_id: UUID,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> dict[str, Any]:
    query = (
        select(Invoice, Vendor.name)
        .join(Invoice.vendor)
        .where(Invoice.id == invoice_id, Invoice.dataset_id.in_(ready(dataset_id)))
    )
    if actor.department_id:
        query = query.where(Invoice.department_id == actor.department_id)
    pair = session.execute(query).one_or_none()
    if pair is None:
        raise HTTPException(404, "Transaction not found")
    invoice, vendor = pair
    po = (
        session.get(PurchaseOrder, invoice.purchase_order_id) if invoice.purchase_order_id else None
    )
    if po and (
        po.dataset_id != dataset_id
        or (actor.department_id and po.department_id != actor.department_id)
    ):
        po = None
    approvals = session.scalars(
        select(ApprovalRecord)
        .where(
            ApprovalRecord.dataset_id == dataset_id,
            or_(
                ApprovalRecord.invoice_id == invoice_id,
                ApprovalRecord.purchase_order_id == invoice.purchase_order_id,
            )
            if po
            else ApprovalRecord.invoice_id == invoice_id,
        )
        .order_by(ApprovalRecord.decided_at, ApprovalRecord.id)
        .limit(100)
    ).all()
    other = aliased(PaymentAllocation)
    linked = aliased(Invoice)
    mixed_scope = (
        select(other.id)
        .join(linked, linked.id == other.invoice_id)
        .where(other.payment_id == Payment.id, linked.department_id != actor.department_id)
        .exists()
    )
    allocations = session.execute(
        select(PaymentAllocation, Payment)
        .join(Payment, PaymentAllocation.payment_id == Payment.id)
        .where(
            PaymentAllocation.dataset_id == dataset_id,
            PaymentAllocation.invoice_id == invoice_id,
            *([~mixed_scope] if actor.department_id else []),
        )
        .order_by(PaymentAllocation.id)
        .limit(100)
    ).all()
    flags = session.scalars(
        select(ControlViolation)
        .join(ControlViolation.run)
        .where(
            ControlViolation.dataset_id == dataset_id,
            ControlViolation.invoice_id == invoice_id,
            *(
                [
                    ControlExecutionRun.parameters["scope"]["department_id"].as_string()
                    == str(actor.department_id)
                ]
                if actor.department_id
                else []
            ),
        )
        .order_by(ControlViolation.id)
        .limit(100)
    ).all()
    return {
        "id": str(invoice.id),
        "invoice_number": invoice.invoice_number,
        "vendor": vendor,
        "invoice_date": invoice.invoice_date,
        "due_date": invoice.due_date,
        "gross_amount": format(invoice.gross_amount, "f"),
        "currency": invoice.currency,
        "status": invoice.status,
        "purchase_order": {"id": str(po.id), "source_record_id": po.source_record_id}
        if po and po.dataset_id == dataset_id
        else None,
        "approvals": [
            {"id": str(a.id), "decision": a.decision, "decided_at": a.decided_at} for a in approvals
        ],
        "payments": [
            {
                "id": str(p.id),
                "reference": p.payment_reference,
                "status": p.status,
                "amount": format(a.amount, "f"),
                "currency": p.currency,
            }
            for a, p in allocations
        ],
        "risk_flags": [
            {"id": str(v.id), "run_id": str(v.run_id), "evidence": v.evidence} for v in flags
        ],
    }


@router.get("/anomalies/runs")
def scoring_runs(
    dataset_id: UUID,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
    limit: int = LIMIT,
    offset: int = OFFSET,
) -> list[dict[str, Any]]:
    run = AnomalyScoringRun
    query = select(run.id, run.model_version_id, run.status, run.created_at).where(
        run.dataset_id.in_(ready(dataset_id))
    )
    if actor.department_id:
        query = query.where(run.department_id == actor.department_id)
    rows = session.execute(
        query.order_by(run.created_at.desc(), run.id).offset(offset).limit(limit)
    )
    return [dict(row._mapping) for row in rows]


@router.get("/audits/remediation")
def remediation(
    dataset_id: UUID,
    as_of: date,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
    limit: int = LIMIT,
    offset: int = OFFSET,
) -> list[dict[str, Any]]:
    task = RemediationAction
    query = (
        visible_tasks(actor)
        .add_columns(AuditFinding.title, AuditFinding.severity)
        .where(task.dataset_id.in_(ready(dataset_id)))
    )
    rows = session.execute(query.order_by(task.due_date, task.id).offset(offset).limit(limit))
    return [
        {
            "id": item.id,
            "finding_id": item.finding_id,
            "owner_id": item.assigned_to_id,
            "finding": title,
            "severity": severity,
            "description": item.description,
            "due_date": item.due_date,
            "status": item.status,
            "progress": item.progress_percent,
            "overdue": overdue(item.due_date, as_of, item.status == "completed"),
        }
        for item, title, severity in rows
    ]


@router.get("/audit-logs")
def audit_logs(
    actor: Actor = PRINCIPAL, session: Session = SESSION, limit: int = LIMIT, offset: int = OFFSET
) -> list[dict[str, Any]]:
    query = select(
        AuditLog.id,
        AuditLog.created_at,
        AuditLog.actor_role,
        AuditLog.action,
        AuditLog.object_type,
        AuditLog.outcome,
        AuditLog.request_id,
    )
    rows = session.execute(
        query.order_by(AuditLog.created_at.desc(), AuditLog.id).offset(offset).limit(limit)
    )
    return [dict(row._mapping) for row in rows]


def record_release(
    session: Session,
    request: Request,
    actor: Actor,
    action: str,
    object_id: UUID,
    dataset_id: UUID | None,
    outcome: AuditOutcome,
) -> None:
    session.add(
        AuditLog(
            actor_id=actor.id,
            actor_role=AccessRole(actor.role),
            action=action,
            object_type="report",
            object_id=object_id,
            dataset_id=dataset_id,
            request_id=UUID(request.state.request_id),
            outcome=outcome,
            safe_metadata={},
        )
    )
    session.commit()


@router.get("/reports/exports/{kind}.{format}")
def export_dataset(
    request: Request,
    kind: Literal[
        "transactions",
        "risks",
        "control_results",
        "control_violations",
        "audit_findings",
        "remediation_actions",
        "data_quality",
        "model_evaluations",
    ],
    format: Literal["csv", "xlsx"],
    dataset_id: UUID,
    offset: int = Query(0, ge=0, le=10_000_000),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Response:
    try:
        if not session.scalar(visible_datasets(actor).where(DatasetGenerationRun.id == dataset_id)):
            raise HTTPException(404, "Dataset unavailable")
        columns, rows = extract(session, actor, dataset_id, kind, offset)
    except HTTPException as error:
        record_release(
            session,
            request,
            actor,
            f"reports.export.{kind}",
            dataset_id,
            None,
            AuditOutcome.DENIED if error.status_code in (403, 404) else AuditOutcome.FAILURE,
        )
        raise
    content = csv_bytes(columns, rows) if format == "csv" else xlsx_bytes(columns, rows)
    record_release(
        session,
        request,
        actor,
        f"reports.export.{kind}",
        dataset_id,
        dataset_id,
        AuditOutcome.SUCCESS,
    )
    media = (
        "text/csv; charset=utf-8"
        if format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return Response(
        content,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="risklens-{kind}-{dataset_id}-{offset}.{format}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Rows-Returned": str(len(rows)),
            "X-Next-Offset": str(offset + len(rows)) if len(rows) == 10_000 else "",
        },
    )


@router.get("/reports/audits/{engagement_id}.pdf")
def audit_pdf(
    request: Request,
    engagement_id: UUID,
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> Response:
    try:
        title, sections = report_sections(session, actor, engagement_id)
    except HTTPException as error:
        record_release(
            session,
            request,
            actor,
            "reports.audit_pdf",
            engagement_id,
            None,
            AuditOutcome.DENIED if error.status_code in (403, 404) else AuditOutcome.FAILURE,
        )
        raise
    content = pdf_bytes(title, sections)
    record_release(
        session, request, actor, "reports.audit_pdf", engagement_id, None, AuditOutcome.SUCCESS
    )
    return Response(
        content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="risklens-audit-{engagement_id}.pdf"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/reports", status_code=202)
def queue_report(
    request: Request,
    body: snapshots.SnapshotRequest,
    tasks: BackgroundTasks,
    idempotency_key: str = Header(min_length=8, max_length=128, pattern="^[A-Za-z0-9._-]+$"),
    actor: Actor = PRINCIPAL,
    session: Session = SESSION,
) -> dict[str, Any]:
    try:
        job = snapshots.queue(session, actor, body, idempotency_key, UUID(request.state.request_id))
    except HTTPException as error:
        record_release(
            session,
            request,
            actor,
            "reports.request",
            body.dataset_id,
            None,
            AuditOutcome.DENIED if error.status_code == 404 else AuditOutcome.FAILURE,
        )
        raise
    result = snapshots.describe(job)
    if job.status == "queued":
        tasks.add_task(snapshots.process, request.app.state.session_factory, job.id)
    record_release(
        session, request, actor, "reports.request", job.id, job.dataset_id, AuditOutcome.SUCCESS
    )
    return result


@router.get("/reports/{report_id}")
def report_job(
    report_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> dict[str, Any]:
    return snapshots.describe(snapshots.owned(session, actor, report_id))


@router.get("/reports/{report_id}/download")
def report_download(
    request: Request, report_id: UUID, actor: Actor = PRINCIPAL, session: Session = SESSION
) -> Response:
    try:
        job = snapshots.owned(session, actor, report_id)
        if job.status != "ready" or not job.content:
            raise HTTPException(409, "Report not ready")
        # Mutable assignments can remove even one finding. Refuse stale snapshots in full.
        content = job.content
        if (
            snapshots.digest(content) != job.checksum
            or snapshots.render(session, actor, job) != content
        ):
            raise HTTPException(409, "Source or access changed. Request a fresh snapshot.")
    except HTTPException as error:
        record_release(
            session,
            request,
            actor,
            "reports.download",
            report_id,
            None,
            AuditOutcome.DENIED if error.status_code == 404 else AuditOutcome.FAILURE,
        )
        raise
    md = job.payload["request"]["kind"] == "audit"
    record_release(
        session, request, actor, "reports.download", report_id, job.dataset_id, AuditOutcome.SUCCESS
    )
    extension = "md" if md else "csv"
    return Response(
        content,
        media_type="text/markdown" if md else "text/csv",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="risklens-{report_id}.{extension}"',
        },
    )
