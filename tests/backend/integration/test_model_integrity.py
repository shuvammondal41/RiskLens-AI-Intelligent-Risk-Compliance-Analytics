from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError
from sqlalchemy.orm import Session

from app.core.enums import DatasetStatus
from app.models import (
    AuditEngagement,
    AuditFinding,
    AuditLog,
    ComplianceDocument,
    DatasetGenerationRun,
    DocumentChunk,
    Invoice,
    InvoiceItem,
    ModelRegistry,
    ModelVersion,
    Payment,
    PaymentAllocation,
    UserRole,
)
from app.modules.p2p.repository import InvoiceRepository

pytestmark = pytest.mark.integration


def new_invoice(graph: dict, source_id: str, **changes) -> Invoice:
    values = dict(
        dataset_id=graph["dataset"].id,
        source_record_id=source_id,
        vendor_id=graph["vendor"].id,
        department_id=graph["department"].id,
        invoice_number="DUPLICATE-IS-ALLOWED",
        invoice_date=date(2026, 1, 2),
        due_date=date(2026, 2, 2),
        currency="USD",
        net_amount=Decimal("1.0000"),
        gross_amount=Decimal("1.0000"),
    )
    return Invoice(**(values | changes))


def test_decimal_round_trip(db_session: Session, source_graph: dict) -> None:
    invoice = source_graph["invoice"]
    invoice.gross_amount = Decimal("1234567890123456.1234")
    line = InvoiceItem(
        dataset_id=invoice.dataset_id,
        source_record_id="line-1",
        invoice_id=invoice.id,
        line_number=1,
        description="Precision fixture",
        quantity=Decimal("0.000001"),
        unit_price=Decimal("12.345678"),
        line_amount=Decimal("0.1234"),
    )
    db_session.add(line)
    db_session.flush()
    db_session.refresh(invoice)
    db_session.refresh(line)
    assert invoice.gross_amount == Decimal("1234567890123456.1234")
    assert isinstance(invoice.gross_amount, Decimal)
    assert line.quantity == Decimal("0.000001")
    assert line.unit_price == Decimal("12.345678")
    assert invoice.created_at.tzinfo is not None


def test_duplicate_invoice_number_and_bad_business_values_are_representable(
    db_session: Session,
    source_graph: dict,
) -> None:
    invoice = new_invoice(
        source_graph, "invoice-2", gross_amount=Decimal("-5.0000"), due_date=date(2025, 1, 1)
    )
    db_session.add(invoice)
    db_session.flush()
    assert len(InvoiceRepository(db_session, invoice.dataset_id).list()) == 2


def test_duplicate_ingestion_identity_is_rejected(db_session: Session, source_graph: dict) -> None:
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(new_invoice(source_graph, "invoice-1"))
            db_session.flush()


def test_orphan_reference_is_rejected(db_session: Session, source_graph: dict) -> None:
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(new_invoice(source_graph, "orphan", vendor_id=uuid4()))
            db_session.flush()


def test_cross_dataset_reference_is_rejected(db_session: Session, source_graph: dict) -> None:
    other = DatasetGenerationRun(
        name=uuid4().hex,
        version=1,
        seed=1,
        generator_version="test",
        schema_version="0003",
        config_hash="b" * 64,
        reporting_start=date(2026, 1, 1),
        reporting_end=date(2026, 2, 1),
    )
    db_session.add(other)
    db_session.flush()
    assert InvoiceRepository(db_session, other.id).get(source_graph["invoice"].id) is None
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(new_invoice(source_graph, "cross-dataset", dataset_id=other.id))
            db_session.flush()


def test_nonfinite_financial_values_are_rejected(db_session: Session, source_graph: dict) -> None:
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.execute(
                text("UPDATE invoices SET gross_amount='NaN'::numeric WHERE id=:id"),
                {"id": source_graph["invoice"].id},
            )


def test_overpayment_is_representable(db_session: Session, source_graph: dict) -> None:
    payment = Payment(
        dataset_id=source_graph["dataset"].id,
        source_record_id="payment-1",
        payment_reference="P1",
        vendor_id=source_graph["vendor"].id,
        account_token="synthetic-token",
        amount=Decimal("200.0000"),
        currency="USD",
        status="executed",
        executed_at=datetime.now(UTC),
    )
    db_session.add(payment)
    db_session.flush()
    allocation = PaymentAllocation(
        dataset_id=payment.dataset_id,
        source_record_id="allocation-1",
        payment_id=payment.id,
        invoice_id=source_graph["invoice"].id,
        amount=Decimal("200.0000"),
    )
    db_session.add(allocation)
    db_session.flush()
    assert allocation.amount > source_graph["invoice"].gross_amount


def test_ready_snapshot_blocks_source_writes(db_session: Session, source_graph: dict) -> None:
    dataset = source_graph["dataset"]
    dataset.status = DatasetStatus.READY
    dataset.output_checksum = "c" * 64
    dataset.record_count = 1
    dataset.completed_at = datetime.now(UTC)
    db_session.flush()
    with pytest.raises(DBAPIError):
        with db_session.begin_nested():
            db_session.add(new_invoice(source_graph, "after-publish"))
            db_session.flush()
    with pytest.raises(DBAPIError):
        with db_session.begin_nested():
            db_session.execute(
                text("UPDATE invoices SET gross_amount=0 WHERE id=:id"),
                {"id": source_graph["invoice"].id},
            )
    with pytest.raises(DBAPIError):
        with db_session.begin_nested():
            db_session.execute(
                text("UPDATE dataset_generation_runs SET status='draft' WHERE id=:id"),
                {"id": dataset.id},
            )


def test_audit_log_is_append_only_for_runtime(db_session: Session, source_graph: dict) -> None:
    log = AuditLog(
        actor_id=source_graph["user"].id,
        actor_role="analyst",
        action="test",
        object_type="invoice",
        object_id=source_graph["invoice"].id,
        request_id=uuid4(),
        outcome="success",
    )
    db_session.add(log)
    db_session.flush()
    with pytest.raises(ProgrammingError):
        with db_session.begin_nested():
            db_session.execute(
                text("UPDATE audit_logs SET action='tampered' WHERE id=:id"), {"id": log.id}
            )
    with pytest.raises(ProgrammingError):
        with db_session.begin_nested():
            db_session.execute(text("DELETE FROM audit_logs WHERE id=:id"), {"id": log.id})


def test_native_transaction_rolls_back_invoice_and_log(
    db_session: Session, source_graph: dict
) -> None:
    invoice_id = uuid4()
    with pytest.raises(RuntimeError, match="abort"):
        with db_session.begin_nested():
            db_session.add(new_invoice(source_graph, "rollback", id=invoice_id))
            db_session.add(
                AuditLog(
                    actor_id=source_graph["user"].id,
                    actor_role="analyst",
                    action="create_invoice",
                    object_type="invoice",
                    object_id=invoice_id,
                    request_id=uuid4(),
                    outcome="success",
                )
            )
            db_session.flush()
            raise RuntimeError("abort")
    assert db_session.get(Invoice, invoice_id) is None
    assert db_session.scalar(select(AuditLog).where(AuditLog.object_id == invoice_id)) is None


def test_single_current_role(db_session: Session, source_graph: dict) -> None:
    roles = db_session.execute(text("SELECT id FROM roles ORDER BY code")).scalars().all()
    assert len(roles) == 4
    db_session.add(UserRole(user_id=source_graph["user"].id, role_id=roles[0]))
    db_session.flush()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(UserRole(user_id=source_graph["user"].id, role_id=roles[1]))
            db_session.flush()


def test_finding_cannot_self_approve_closure(db_session: Session, source_graph: dict) -> None:
    engagement = AuditEngagement(
        dataset_id=source_graph["dataset"].id,
        code="A1",
        title="Test",
        scope="Synthetic",
        lead_id=source_graph["user"].id,
        period_start=date(2026, 1, 1),
        period_end=date(2026, 2, 1),
    )
    db_session.add(engagement)
    db_session.flush()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                AuditFinding(
                    dataset_id=engagement.dataset_id,
                    engagement_id=engagement.id,
                    title="Test",
                    description="Test",
                    recommendation="Test",
                    severity="high",
                    created_by_id=source_graph["user"].id,
                    owner_id=source_graph["user"].id,
                    reviewed_by_id=source_graph["user"].id,
                    reviewed_at=datetime.now(UTC),
                    status="closed",
                    due_date=date(2026, 3, 1),
                )
            )
            db_session.flush()


def test_model_submitter_cannot_approve_model(db_session: Session, source_graph: dict) -> None:
    model = ModelRegistry(name=uuid4().hex, description="Synthetic evaluation")
    db_session.add(model)
    db_session.flush()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ModelVersion(
                    model_id=model.id,
                    version=1,
                    training_dataset_id=source_graph["dataset"].id,
                    submitted_by_id=source_graph["user"].id,
                    approved_by_id=source_graph["user"].id,
                    approved_at=datetime.now(UTC),
                    status="approved",
                    artifact_key="test/model.json",
                    artifact_checksum="d" * 64,
                    feature_schema={},
                )
            )
            db_session.flush()


def test_embedding_dimensions_match_metadata(db_session: Session, source_graph: dict) -> None:
    document = ComplianceDocument(
        document_key=uuid4().hex,
        version=1,
        title="Test policy",
        source_reference="original fixture",
        content_checksum="e" * 64,
        content="Test policy",
        uploaded_by_id=source_graph["user"].id,
    )
    db_session.add(document)
    db_session.flush()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=0,
                    content="Test",
                    content_checksum="f" * 64,
                    chunker_version="test",
                    embedding_model="test-embedding",
                    embedding_dimensions=4,
                    embedding=[0.1, 0.2, 0.3],
                )
            )
            db_session.flush()
