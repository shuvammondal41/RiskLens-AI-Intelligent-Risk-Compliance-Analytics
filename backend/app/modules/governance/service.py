"""Atomic bounded staging; this module never writes canonical P2P records."""

import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import models
from app.modules.risk.controls.access import Actor

from .parsing import PARSER_VERSION, Parsed
from .quality import (
    VERSION,
    Policy,
    authorize_upload,
    check_upload_scope,
    digest,
    uuid_ok,
    validate,
)


def audit(
    session: Session,
    actor: Actor,
    dataset_id: UUID | None,
    action: str,
    object_id: UUID,
    outcome: str = "success",
) -> None:
    session.add(
        models.AuditLog(
            actor_id=actor.id,
            actor_role=actor.role,
            dataset_id=dataset_id,
            action=action,
            object_type="data_quality",
            object_id=object_id,
            request_id=uuid4(),
            outcome=outcome,
            safe_metadata={},
        )
    )


def code_hash() -> str:
    return hashlib.sha256(
        b"".join(
            Path(__file__).with_name(n).read_bytes()
            for n in ("parsing.py", "quality.py", "service.py")
        )
    ).hexdigest()


def get_upload(session: Session, actor: Actor, upload_id: UUID) -> models.IngestionUpload:
    row = session.get(models.IngestionUpload, upload_id)
    if not row or (actor.department_id and row.department_id != actor.department_id):
        raise HTTPException(404, "Upload not found")
    return row


def get_run(session: Session, actor: Actor, run_id: UUID) -> models.QualityValidationRun:
    row = session.get(models.QualityValidationRun, run_id)
    if not row:
        raise HTTPException(404, "Validation not found")
    get_upload(session, actor, row.upload_id)
    return row


def lock(session: Session, key: str) -> None:
    session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": key})


def store_upload(
    session: Session, actor: Actor, dataset_id: UUID, data: bytes, filename: str, parsed: Parsed
) -> UUID:
    authorize_upload(actor.role)
    check_upload_scope(parsed.rows, str(actor.department_id) if actor.department_id else None)
    source = session.get(models.DatasetGenerationRun, dataset_id)
    if not source or source.status != "ready":
        raise HTTPException(422, "A ready reference snapshot is required")
    lock(session, f"ingestion:{actor.id}")
    count = session.scalar(
        select(func.count())
        .select_from(models.IngestionUpload)
        .where(
            models.IngestionUpload.uploaded_by_id == actor.id,
            models.IngestionUpload.created_at >= datetime.now(UTC) - timedelta(days=1),
        )
    )
    if count is not None and count >= 50:
        raise HTTPException(429, "Daily upload limit reached")
    uid = uuid4()
    session.add(
        models.IngestionUpload(
            id=uid,
            dataset_id=dataset_id,
            uploaded_by_id=actor.id,
            department_id=actor.department_id,
            filename=filename,
            format=filename.rsplit(".", 1)[1].lower(),
            file_hash=hashlib.sha256(data).hexdigest(),
            content=data,
            rows=parsed.rows,
            manifest={
                "source": "synthetic_user_upload",
                "parser_version": PARSER_VERSION,
                "size_bytes": len(data),
                "headers": parsed.headers,
                "row_count": len(parsed.rows),
                "transformations": parsed.transformations,
                "reference_checksum": source.output_checksum,
                "promotion": "staging_only",
                "implementation_hash": code_hash(),
            },
        )
    )
    audit(session, actor, dataset_id, "quality.upload", uid)
    session.commit()
    return uid


def reference_data(session: Session, upload: models.IngestionUpload) -> dict[str, Any]:
    # Select only references named by bounded input; no arbitrary table names or filters.
    rows = upload.rows

    def ids(field: str) -> set[UUID]:
        return {UUID(r[field]) for r in rows if uuid_ok(r.get(field, ""))}

    def records(model: Any, wanted: set[UUID]) -> list[Any]:
        query = select(model).where(model.dataset_id == upload.dataset_id, model.id.in_(wanted))
        if upload.department_id and model in (models.PurchaseOrder, models.Invoice):
            query = query.where(model.department_id == upload.department_id)
        return list(session.scalars(query))

    vendors = records(models.Vendor, ids("vendor_id"))
    pos = records(models.PurchaseOrder, ids("purchase_order_id"))
    approvals = records(models.ApprovalRecord, ids("approval_id"))
    # Invoice targets are scoped before approval details enter the reference map.
    invoices = records(models.Invoice, {a.invoice_id for a in approvals if a.invoice_id})
    allowed_invoices = {i.id for i in invoices}
    query = select(
        models.Invoice.vendor_id, models.Invoice.invoice_number, models.Invoice.source_record_id
    ).where(
        models.Invoice.dataset_id == upload.dataset_id,
        models.Invoice.vendor_id.in_(ids("vendor_id")),
    )
    if upload.department_id:
        query = query.where(models.Invoice.department_id == upload.department_id)
    keys = list(session.execute(query.limit(200_001)))
    if len(keys) > 200_000:
        raise HTTPException(422, "Reference comparison limit exceeded; narrow the upload")
    departments = list(
        session.scalars(
            select(models.Department.id).where(models.Department.id.in_(ids("department_id")))
        )
    )
    return {
        "vendors": {str(v.id): {} for v in vendors},
        "purchase_orders": {
            str(p.id): {
                "vendor_id": str(p.vendor_id),
                "department_id": str(p.department_id),
                "currency": p.currency,
            }
            for p in pos
        },
        "approvals": {
            str(a.id): {"invoice_id": str(a.invoice_id), "decision": str(a.decision)}
            for a in approvals
            if a.invoice_id in allowed_invoices
        },
        "invoices": {
            str(i.id): {
                "vendor_id": str(i.vendor_id),
                "department_id": str(i.department_id),
                "invoice_number": i.invoice_number,
            }
            for i in invoices
        },
        "invoice_keys": sorted({(str(v), n.strip().casefold(), sid) for v, n, sid in keys}),
        "departments": sorted(str(d) for d in departments),
    }


def run_validation(
    session: Session, actor: Actor, upload: models.IngestionUpload, policy: Policy
) -> models.QualityValidationRun:
    authorize_upload(actor.role)
    lock(session, f"quality:{upload.id}")
    refs = reference_data(session, upload)
    # A fingerprint serializes unchanged reruns, including versioned reference facts and code.
    report = validate(upload.rows, upload.manifest["headers"], refs, policy)
    fingerprint = digest(
        {
            "upload": str(upload.id),
            "file": upload.file_hash,
            "policy": report["policy"],
            "reference": report["reference_hash"],
            "version": VERSION,
            "code": code_hash(),
        }
    )
    existing = session.scalar(
        select(models.QualityValidationRun).where(
            models.QualityValidationRun.fingerprint == fingerprint
        )
    )
    if existing:
        session.rollback()
        return existing
    count = session.scalar(
        select(func.count())
        .select_from(models.QualityValidationRun)
        .where(models.QualityValidationRun.upload_id == upload.id)
    )
    if count is not None and count >= 100:
        raise HTTPException(429, "Validation version limit reached")
    report["implementation_hash"] = code_hash()
    row = models.QualityValidationRun(
        id=uuid4(),
        upload_id=upload.id,
        requested_by_id=actor.id,
        fingerprint=fingerprint,
        report=report,
    )
    session.add(row)
    audit(session, actor, upload.dataset_id, "quality.validate", row.id)
    session.commit()
    return row
