"""Hand-calculated source ledger. Exercise actual SQL against migrated PostgreSQL."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from app import models as m
from app.modules.reporting.indicators import calculate
from app.modules.risk.controls.access import Actor


@pytest.mark.integration
def test_fifteen_indicators_at_invoice_order_payment_and_vendor_grains(db_session, source_graph):
    s, g = db_session, source_graph
    ds, emp, dept = g["dataset"], g["employee"], g["department"]
    v = g["vendor"]
    start = datetime(2025, 1, 1, tzinfo=UTC)

    def day(n):
        return start.replace(day=n)

    def add(cls, **values):
        row = cls(dataset_id=ds.id, source_record_id=uuid4().hex, **values)
        s.add(row)
        s.flush()
        return row

    def approve(n, limit=100, **target):
        add(
            m.ApprovalRecord,
            actor_id=emp.id,
            decision="approved",
            decided_at=day(n),
            authority_amount=limit,
            currency="USD",
            **target,
        )

    other = add(
        m.Vendor, vendor_number="V2", name="Second", onboarded_at=start, tax_identifier="T2"
    )
    approve(1, vendor_id=other.id)
    for vendor in [v, other]:
        add(m.VendorStatusEvent, vendor_id=vendor.id, status="active", effective_at=start)
        add(
            m.VendorBankAccountHistory,
            vendor_id=vendor.id,
            account_token="shared",
            valid_from=start,
        )
    add(m.VendorStatusEvent, vendor_id=v.id, status="blocked", effective_at=day(5))
    add(m.VendorStatusEvent, vendor_id=v.id, status="active", effective_at=day(8))

    for k in range(2):
        po = add(
            m.PurchaseOrder,
            vendor_id=v.id,
            department_id=dept.id,
            requester_id=emp.id,
            order_number=str(k),
            ordered_at=day(2),
            currency="USD",
            total_amount=6000,
            status="approved",
        )
        approve(2, 10000, purchase_order_id=po.id)
    line = add(
        m.PurchaseOrderItem,
        purchase_order_id=po.id,
        line_number=1,
        description="Part",
        quantity=1,
        unit_price=90,
        line_amount=90,
    )

    def invoice(vendor, order=None):
        return add(
            m.Invoice,
            vendor_id=vendor.id,
            purchase_order_id=order,
            department_id=dept.id,
            submitted_by_id=emp.id,
            invoice_number="A",
            invoice_date=day(3).date(),
            due_date=day(6).date(),
            currency="USD",
            net_amount=100,
            gross_amount=100,
            status="posted",
        )

    first = invoice(v, po.id)
    add(
        m.InvoiceItem,
        invoice_id=first.id,
        purchase_order_item_id=line.id,
        line_number=1,
        description="Part",
        quantity=1,
        unit_price=100,
        line_amount=100,
    )
    second = invoice(v)
    invoice(other)
    approve(7, 90, invoice_id=first.id)
    approve(4, invoice_id=second.id)
    for inv, n, value in [(first, 5, 80), (first, 8, 30), (second, 9, 10)]:
        payment = add(
            m.Payment,
            vendor_id=v.id,
            payment_reference=str(n),
            account_token="shared",
            amount=value,
            currency="USD",
            executed_at=day(n),
            status="executed",
        )
        add(m.PaymentAllocation, payment_id=payment.id, invoice_id=inv.id, amount=value)
    ds.output_checksum = "a" * 64
    ds.completed_at = day(12)
    ds.record_count = 4
    ds.status = "ready"
    s.flush()
    actor = Actor(g["user"].id, "analyst", dept.id)

    def indicators(end):
        return {
            r["code"]: r
            for r in calculate(s, actor, ds.id, start.date(), day(end).date(), "USD", None)["items"]
        }

    items = indicators(10)
    expected = [
        ("66.67", 3),
        ("100.00", 2),
        ("66.67", 3),
        ("66.67", 3),
        ("100.00", 1),
        ("100.00", 1),
        ("33.33", 3),
        ("100.00", 2),
        ("66.67", 3),
        ("100.00", 2),
        ("100.00", 1),
        ("190.0000", 3),
        ("10.0000", 3),
        ("33.33", 3),
        ("100.00", 1),
    ]
    for n, (value, count) in enumerate(expected, 1):
        row = items[f"K{n:02}"]
        assert (row["value"], row["evaluated"]) == (value, count), row
    assert Decimal(items["K15"]["denominator"]) == 120
    boundary = indicators(6)
    assert boundary["K12"]["value"] == "0.0000" and boundary["K11"]["value"] is None
    assert boundary["K13"]["value"] == "0.0000" and boundary["K14"]["value"] == "100.00"
