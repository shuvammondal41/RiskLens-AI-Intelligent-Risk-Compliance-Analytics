"""Check the independent SQL oracle on hand-authored events before using it at scale."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import text

from app import models as m
from tests.control_reference import QUERIES


@pytest.mark.integration
def test_reference_queries_identify_only_expected_targets(db_session, source_graph):
    g = source_graph
    ds, emp, dept = g["dataset"], g["employee"], g["department"]
    v = g["vendor"]
    emp.bank_account_token = "common"

    def at(day, hour=12):
        return datetime(2025, 1, day, hour, tzinfo=UTC)

    # The shared source graph contributes one more posted invoice with no order.
    inherited = g["invoice"]
    inherited.invoice_date = at(7).date()
    inherited.due_date = at(12).date()

    def add(cls, **values):
        row = cls(dataset_id=ds.id, source_record_id=uuid4().hex, **values)
        db_session.add(row)
        db_session.flush()
        return row

    other = add(m.Vendor, vendor_number="V2", name="Other")
    banks = [
        add(
            m.VendorBankAccountHistory,
            vendor_id=x.id,
            account_token="common",
            valid_from=at(1),
            changed_by_id=emp.id,
        )
        for x in (v, other)
    ]
    for n, enabled in [(1, True), (4, False), (5, True)]:
        add(
            m.EmployeeIdentityEvent,
            employee_id=emp.id,
            identity_ref="STAFF",
            effective_at=at(n, 0),
            is_active=enabled,
        )
        add(
            m.VendorStatusEvent,
            vendor_id=v.id,
            status="active" if enabled else "blocked",
            effective_at=at(n, 0),
        )

    orders = [
        add(
            m.PurchaseOrder,
            vendor_id=v.id,
            department_id=dept.id,
            requester_id=emp.id,
            order_number=str(k),
            ordered_at=at(2),
            currency="USD",
            total_amount=6000,
            status="approved",
        )
        for k in range(2)
    ]
    po = orders[0]
    line = add(
        m.PurchaseOrderItem,
        purchase_order_id=po.id,
        line_number=1,
        description="Part",
        quantity=1,
        unit_price=90,
        line_amount=90,
    )

    def invoice(vendor, number, order=None):
        return add(
            m.Invoice,
            vendor_id=vendor.id,
            purchase_order_id=order,
            department_id=dept.id,
            submitted_by_id=emp.id,
            invoice_number=number,
            invoice_date=at(3).date(),
            due_date=at(7).date(),
            currency="USD",
            net_amount=100,
            gross_amount=100,
            status="posted",
        )

    first = invoice(v, "A", po.id)
    add(
        m.InvoiceItem,
        invoice_id=first.id,
        purchase_order_item_id=line.id,
        line_number=1,
        description="Part",
        quantity=1,
        unit_price=90,
        line_amount=90,
    )
    second = invoice(v, " a ")
    blank = invoice(other, " ")
    add(
        m.ApprovalRecord,
        actor_id=emp.id,
        decision="approved",
        decided_at=at(3),
        authority_amount=90,
        currency="USD",
        invoice_id=first.id,
    )

    def pay(inv, when):
        p = add(
            m.Payment,
            vendor_id=v.id,
            payment_reference="repeat",
            account_token="common",
            bank_account_history_id=banks[0].id,
            created_by_id=emp.id,
            executed_at=when,
            amount=100,
            currency="USD",
            status="executed",
        )
        add(m.PaymentAllocation, payment_id=p.id, invoice_id=inv.id, amount=100)
        return p

    saturday = pay(first, at(4, 3))
    monday = pay(second, at(6))
    # Monday is independently released but still lacks invoice signoff.
    reviewer = add(
        m.Employee,
        employee_number="E2",
        department_id=dept.id,
        name="Reviewer",
        approval_limit=100,
        currency="USD",
    )
    add(
        m.EmployeeIdentityEvent,
        employee_id=reviewer.id,
        identity_ref="STAFF2",
        effective_at=at(1),
        is_active=True,
    )
    add(
        m.ApprovalRecord,
        actor_id=reviewer.id,
        decision="approved",
        decided_at=at(5),
        authority_amount=100,
        currency="USD",
        payment_id=monday.id,
    )
    claim = add(
        m.ExpenseClaim,
        employee_id=emp.id,
        department_id=dept.id,
        claim_number="E",
        amount=5001,
        expense_date=at(6).date(),
        submitted_at=at(7),
        currency="USD",
        status="submitted",
        description="Travel",
    )

    # These expectations derive directly from the fixture, independent of recipe labels
    # and the production control engine. A blank invoice also lacks an order.
    expected = [
        [first, second],
        [saturday, monday],
        [second, blank, inherited],
        [first],
        [first],
        [first],
        [saturday],
        [saturday],
        [saturday],
        orders,
        [saturday],
        [v, other],
        [v, other],
        [saturday],
        [saturday],
        [blank],
        [saturday, monday],
        [claim],
        [monday],
        [saturday],
    ]
    assert len(QUERIES) == len(expected) == 20
    for index, rows in enumerate(expected, 1):
        code = f"RC-{index:03}"
        query = text(QUERIES[code])
        actual = set(db_session.scalars(query, dict(did=ds.id, cut=at(31))))
        assert actual == {row.id for row in rows}, code
        assert not db_session.scalars(query, dict(did=uuid4(), cut=at(31))).all(), code
