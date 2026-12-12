from datetime import date
from decimal import Decimal

import pytest

from .helpers import T


@pytest.fixture
def tables():
    return {
        "employees": [
            {"id": "e1", "is_active": True, "bank_account_token": "salary", "user_id": "u1"},
            {"id": "e2", "is_active": True, "bank_account_token": "salary2", "user_id": "u2"},
        ],
        "users": [{"id": "u1", "is_active": True}, {"id": "u2", "is_active": True}],
        "vendors": [{"id": "v1"}, {"id": "v2"}],
        "vendor_status_events": [
            {"id": "s1", "vendor_id": "v1", "status": "active", "effective_at": T.replace(day=1)}
        ],
        "vendor_bank_account_history": [
            {
                "id": "b1",
                "vendor_id": "v1",
                "account_token": "bank1",
                "valid_from": T.replace(day=1),
                "approved_at": T.replace(day=1),
                "approved_by_id": "e2",
                "changed_by_id": "e1",
            }
        ],
        "purchase_orders": [
            {
                "id": "o1",
                "vendor_id": "v1",
                "requester_id": "e1",
                "department_id": "d1",
                "ordered_at": T.replace(day=2),
                "currency": "USD",
                "total_amount": Decimal(100),
                "status": "approved",
            }
        ],
        "purchase_order_items": [
            {
                "id": "ol1",
                "purchase_order_id": "o1",
                "quantity": Decimal(2),
                "unit_price": Decimal(50),
            }
        ],
        "goods_receipts": [{"id": "g1", "received_at": T.replace(day=3), "kind": "receipt"}],
        "goods_receipt_items": [
            {
                "id": "gl1",
                "goods_receipt_id": "g1",
                "purchase_order_item_id": "ol1",
                "quantity": Decimal(2),
            }
        ],
        "invoices": [
            {
                "id": "i1",
                "vendor_id": "v1",
                "invoice_number": "I-1",
                "purchase_order_id": "o1",
                "submitted_by_id": "e1",
                "department_id": "d1",
                "invoice_date": date(2025, 1, 4),
                "currency": "USD",
                "net_amount": Decimal(100),
                "gross_amount": Decimal(100),
                "status": "posted",
            }
        ],
        "invoice_items": [
            {
                "id": "il1",
                "invoice_id": "i1",
                "purchase_order_item_id": "ol1",
                "unit_price": Decimal(50),
                "quantity": Decimal(2),
            }
        ],
        "payments": [
            {
                "id": "p1",
                "vendor_id": "v1",
                "payment_reference": "P-1",
                "created_by_id": "e1",
                "executed_at": T,
                "currency": "USD",
                "amount": Decimal(100),
                "status": "executed",
                "bank_account_history_id": "b1",
                "account_token": "bank1",
            }
        ],
        "payment_allocations": [
            {"id": "a1", "payment_id": "p1", "invoice_id": "i1", "amount": Decimal(100)}
        ],
        "expense_claims": [
            {
                "id": "x1",
                "employee_id": "e1",
                "department_id": "d1",
                "expense_date": date(2025, 1, 4),
                "currency": "USD",
                "amount": Decimal(100),
                "status": "approved",
            }
        ],
        "approval_records": [
            {
                "id": "ap1",
                "payment_id": "p1",
                "actor_id": "e2",
                "decided_at": T.replace(hour=14),
                "authority_amount": Decimal(100),
                "currency": "USD",
                "decision": "approved",
            },
            {
                "id": "ap2",
                "invoice_id": "i1",
                "actor_id": "e2",
                "decided_at": T.replace(day=4),
                "authority_amount": Decimal(100),
                "currency": "USD",
                "decision": "approved",
            },
        ],
    }
