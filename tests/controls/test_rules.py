from copy import deepcopy
from datetime import timedelta
from decimal import Decimal

import pytest

from app.modules.risk.controls.engine import decimal, execute, exposure, parameters, run
from app.modules.risk.controls.registry import REGISTRY

from .helpers import T, snapshot


def violate(t, code):
    number = int(code[-3:])
    if number == 1:
        t["invoices"].append(t["invoices"][0] | {"id": "i2", "invoice_number": " i-1 "})
    elif number == 2:
        t["payments"].append(t["payments"][0] | {"id": "p2"})
    elif number == 3:
        t["invoices"][0]["purchase_order_id"] = None
    elif number == 4:
        t["invoices"][0]["net_amount"] += Decimal("0.0101")
    elif number == 5:
        t["goods_receipt_items"] = []
    elif number == 6:
        t["goods_receipt_items"][0]["quantity"] -= Decimal("0.000002")
    elif number == 7:
        t["employees"][1]["is_active"] = False
    elif number == 8:
        t["approval_records"][0]["actor_id"] = "e1"
    elif number == 9:
        t["payments"][0]["amount"] += Decimal("0.0001")
    elif number == 10:
        t["purchase_orders"][0]["total_amount"] = Decimal(6000)
        t["purchase_orders"].append(
            t["purchase_orders"][0]
            | {"id": "o2", "ordered_at": t["purchase_orders"][0]["ordered_at"] + timedelta(hours=1)}
        )
    elif number == 11:
        t["vendor_status_events"].append(
            {
                "id": "s2",
                "vendor_id": "v1",
                "effective_at": T - timedelta(seconds=1),
                "status": "inactive",
            }
        )
    elif number == 12:
        t["vendor_bank_account_history"].append(
            t["vendor_bank_account_history"][0] | {"id": "b2", "vendor_id": "v2"}
        )
    elif number == 13:
        t["employees"][0]["bank_account_token"] = "bank1"
    elif number == 14:
        t["payments"][0]["executed_at"] = T.replace(day=11)
    elif number == 15:
        t["payments"][0]["executed_at"] = T.replace(hour=18)
    elif number == 16:
        t["invoices"][0]["invoice_number"] = "  "
    elif number == 17:
        t["vendor_bank_account_history"][0]["approved_at"] = T + timedelta(microseconds=1)
    elif number == 18:
        t["expense_claims"][0]["amount"] = Decimal("5000.0001")
    elif number == 19:
        t["approval_records"][1]["decided_at"] = T + timedelta(microseconds=1)
    elif number == 20:
        t["users"][0]["is_active"] = False


@pytest.mark.parametrize("code", REGISTRY)
def test_positive(code, tables):
    violate(tables, code)
    result = run(snapshot(tables), code)
    assert result.exceptions, code
    assert result.exceptions[0]["conclusion"] == REGISTRY[code].conclusion


@pytest.mark.parametrize("code", REGISTRY)
def test_negative(code, tables):
    result = run(snapshot(tables), code)
    assert not result.exceptions and not result.not_evaluated
    assert result.records_processed >= 1


@pytest.mark.parametrize("code", REGISTRY)
def test_boundary(code, tables):
    n = int(code[-3:])
    if n == 1:
        tables["invoices"].append(tables["invoices"][0] | {"id": "i2", "currency": "EUR"})
    elif n == 2:
        tables["payments"].append(tables["payments"][0] | {"id": "p2", "status": "reversed"})
    elif n == 3:
        tables["invoices"][0]["status"] = "void"
    elif n == 4:
        tables["invoices"][0]["net_amount"] += Decimal("0.01")
    elif n == 5:
        tables["goods_receipt_items"][0]["quantity"] = Decimal("0.000001")
    elif n == 6:
        tables["goods_receipt_items"][0]["quantity"] -= Decimal("0.000001")
    elif n == 7:
        tables["approval_records"][0]["decided_at"] = T
    elif n == 8:
        tables["employees"][0]["name"] = tables["employees"][1]["name"] = "Same display name"
    elif n == 9:
        tables["approval_records"][0]["authority_amount"] = tables["payments"][0]["amount"]
    elif n == 10:
        tables["purchase_orders"][0]["total_amount"] = Decimal(5000)
        tables["purchase_orders"].append(tables["purchase_orders"][0] | {"id": "o2"})
    elif n == 11:
        tables["vendor_status_events"].append(
            {
                "id": "s2",
                "vendor_id": "v1",
                "status": "inactive",
                "effective_at": T + timedelta(microseconds=1),
            }
        )
    elif n == 12:
        tables["vendor_bank_account_history"].append(
            tables["vendor_bank_account_history"][0]
            | {"id": "b2", "vendor_id": "v2", "valid_to": T}
        )
    elif n == 13:
        tables["employees"][0]["bank_account_token"] = "bank1-extra"
    elif n == 14:
        tables["payments"][0]["executed_at"] = T.replace(day=10, hour=23, minute=59)
    elif n == 15:
        tables["payments"][0]["executed_at"] = T.replace(hour=8)
    elif n == 16:
        tables["invoices"][0]["invoice_number"] = "  I-1  "
    elif n == 17:
        tables["vendor_bank_account_history"][0]["approved_at"] = T
    elif n == 18:
        tables["expense_claims"][0]["amount"] = Decimal(5000)
    elif n == 19:
        tables["approval_records"][1]["decided_at"] = T
    elif n == 20:
        tables["employees"][0]["is_active"] = False
    assert not run(snapshot(tables), code).exceptions


@pytest.mark.parametrize("code", REGISTRY)
def test_regression_order_and_repeat(code, tables):
    violate(tables, code)
    original = deepcopy(tables)
    first = run(snapshot(tables), code)
    reordered = {name: list(reversed(rows)) for name, rows in tables.items()}
    second = run(snapshot(reordered), code)
    assert first.exceptions == second.exceptions
    assert first.not_evaluated == second.not_evaluated
    assert tables == original
    assert len({item["result_key"] for item in first.exceptions}) == len(first.exceptions)


def test_exposure_never_adds_payment_and_invoice(tables):
    violate(tables, "RC-003")
    violate(tables, "RC-015")
    s = snapshot(tables)
    results = execute(s, ["RC-003", "RC-015"])
    assert exposure(s, results + results)["by_currency"] == {"USD": "100"}
    assert exposure(s, results)["unique_obligations"] == 1


def test_partial_receipts_returns_and_multiline(tables):
    tables["goods_receipt_items"][0]["quantity"] = Decimal(1)
    tables["goods_receipt_items"].append(tables["goods_receipt_items"][0] | {"id": "gl2"})
    assert not run(snapshot(tables), "RC-006").exceptions
    tables["goods_receipts"].append({"id": "g2", "received_at": T, "kind": "return"})
    tables["goods_receipt_items"].append(
        {
            "id": "gl3",
            "goods_receipt_id": "g2",
            "purchase_order_item_id": "ol1",
            "quantity": Decimal(1),
        }
    )
    assert run(snapshot(tables), "RC-006").exceptions


def test_department_scope_and_future_status(tables):
    assert run(snapshot(tables, department_id="other"), "RC-014").records_processed == 0
    tables["vendor_status_events"][0]["effective_at"] = T + timedelta(days=1)
    result = run(snapshot(tables), "RC-011")
    assert result.not_evaluated and not result.exceptions


def test_missing_bank_and_user_are_not_clean_passes(tables):
    tables["employees"][0].pop("bank_account_token")
    tables["employees"][0]["user_id"] = None
    assert run(snapshot(tables), "RC-013").not_evaluated
    assert run(snapshot(tables), "RC-020").not_evaluated


def test_rejected_approval_supersedes_old_approval(tables):
    tables["approval_records"].append(
        tables["approval_records"][1]
        | {"id": "ap3", "decision": "rejected", "decided_at": T.replace(hour=14)}
    )
    assert run(snapshot(tables), "RC-019").exceptions


@pytest.mark.parametrize("value", [float("nan"), float("inf"), 0.1, "NaN", "Infinity", True])
def test_reject_unsafe_money(value):
    with pytest.raises(ValueError):
        decimal(value)


@pytest.mark.parametrize(
    "code, params",
    [
        ("RC-004", {"amount_tolerance": "NaN"}),
        ("RC-015", {"start_hour": 18}),
        ("RC-010", {"window_days": -1}),
        ("RC-014", {"weekend_days": [7]}),
        ("RC-014", {"weekend_days": []}),
        ("RC-016", {"required_fields": [{}]}),
        ("RC-016", {"required_fields": []}),
        ("RC-016", {"required_fields": ["password"]}),
        ("RC-001", {"sql": "DROP"}),
    ],
)
def test_policy_validation(code, params):
    with pytest.raises(ValueError):
        parameters(code, params)


def test_partial_invoice_not_compared_to_full_order(tables):
    tables["invoice_items"][0]["quantity"] = Decimal(1)
    tables["invoices"][0]["net_amount"] = Decimal(50)
    assert not run(snapshot(tables), "RC-004").exceptions


def test_department_duplicate_context_does_not_leak_other_department(tables):
    violate(tables, "RC-001")
    tables["invoices"][1]["department_id"] = "d2"
    assert not run(snapshot(tables, department_id="d1"), "RC-001").exceptions


def test_mixed_department_payment_is_excluded(tables):
    tables["invoices"].append(tables["invoices"][0] | {"id": "i2", "department_id": "d2"})
    tables["payment_allocations"].append(
        tables["payment_allocations"][0] | {"id": "a2", "invoice_id": "i2"}
    )
    assert run(snapshot(tables, department_id="d1"), "RC-014").records_processed == 0


def test_split_window_includes_prior_period_context(tables):
    violate(tables, "RC-010")
    from datetime import date

    from app.modules.risk.controls.engine import Scope, Snapshot

    s = Snapshot(tables, Scope(date(2025, 1, 2), date(2025, 1, 31), T.replace(day=31)))
    tables["purchase_orders"][0]["ordered_at"] = T.replace(day=1, hour=23)
    assert run(s, "RC-010").exceptions


def test_evaluation_preserves_false_positive_and_false_negative(tables):
    from app.modules.risk.controls.engine import Result
    from app.modules.risk.controls.evaluate import evaluate

    tables["invoices"].append(tables["invoices"][0] | {"id": "i2"})
    labels = [{"entity_table": "invoices", "entity_id": "i1", "scenario": "duplicate_invoices"}]
    result = Result("RC-001", exceptions=[{"target_table": "invoices", "target_id": "i2"}])
    metric = evaluate(snapshot(tables), [result], labels)["RC-001"]
    assert (metric["true_positives"], metric["false_positives"], metric["false_negatives"]) == (
        0,
        1,
        1,
    )
    assert metric["precision"] == 0 and metric["recall"] == 0


def test_no_recipe_reference_does_not_fabricate_perfect_scores(tables):
    from app.modules.risk.controls.evaluate import evaluate

    result = run(snapshot(tables), "RC-013")
    metric = evaluate(snapshot(tables), [result], [])["RC-013"]
    assert metric["precision"] is None and metric["recall"] is None


def test_missing_initiator_is_not_evaluated_and_user_alias_is_self_approval(tables):
    tables["payments"][0]["created_by_id"] = None
    assert run(snapshot(tables), "RC-008").not_evaluated
    tables["payments"][0]["created_by_id"] = "e1"
    tables["employees"][1]["user_id"] = tables["employees"][0]["user_id"]
    assert run(snapshot(tables), "RC-008").exceptions


def test_exposure_missing_target_fails_without_inventing_zero(tables):
    from app.modules.risk.controls.engine import Result

    result = Result("RC-001", exceptions=[{"target_table": "invoices", "target_id": "absent"}])
    with pytest.raises(ValueError, match="required referenced record"):
        exposure(snapshot(tables), [result])


def test_exposure_broken_allocation_cannot_publish_partial_total(tables):
    from app.modules.risk.controls.engine import Result

    tables["payment_allocations"].append(
        tables["payment_allocations"][0] | {"id": "unresolved", "invoice_id": "absent"}
    )
    result = Result(
        "RC-002",
        exceptions=[{"target_table": "payments", "target_id": tables["payments"][0]["id"]}],
    )
    with pytest.raises(ValueError, match="required referenced record"):
        exposure(snapshot(tables), [result])


@pytest.mark.parametrize("code", ["RC-007", "RC-008", "RC-009", "RC-019"])
def test_missing_allocated_invoice_fails_corrupt_control_input(tables, code):
    tables["payment_allocations"][0]["invoice_id"] = "absent"
    with pytest.raises(ValueError, match="required referenced record"):
        run(snapshot(tables), code)


def test_exposure_excludes_void_and_out_of_window_obligations_on_shared_targets(tables):
    from app.modules.risk.controls.engine import Result

    invoice = tables["invoices"][0]
    for key, change in (
        ("void", {"status": "void"}),
        ("old", {"invoice_date": T.date() - timedelta(days=90)}),
    ):
        tables["invoices"].append(invoice | {"id": key} | change)
        tables["payment_allocations"].append(
            tables["payment_allocations"][0] | {"id": key, "invoice_id": key}
        )
    result = Result(
        "RC-009",
        exceptions=[
            {"target_table": table, "target_id": tables[table][0]["id"]}
            for table in ("payments", "purchase_orders")
        ],
    )
    report = exposure(snapshot(tables), [result])
    assert report["by_currency"] == {"USD": "100"} and report["unique_obligations"] == 1
    invoice["status"] = "void"
    assert exposure(snapshot(tables), [result])["unquantified_exceptions"] == 2


def test_header_mismatch_is_counted_once_with_line_and_receipt_failures(tables):
    tables["invoices"][0]["net_amount"] += Decimal("0.01")
    assert not run(snapshot(tables), "RC-006").exceptions
    tables["invoices"][0]["net_amount"] += Decimal("0.0001")
    assert len(run(snapshot(tables), "RC-006").exceptions) == 1
    tables["goods_receipts"].clear()
    assert len(run(snapshot(tables), "RC-006").exceptions) == 1


def test_payment_authority_and_invoice_chronology_are_distinct(tables):
    tables["approval_records"][1]["decided_at"] = T + timedelta(seconds=1)
    assert run(snapshot(tables), "RC-019").exceptions
    assert not run(snapshot(tables), "RC-007").exceptions
    tables["approval_records"].clear()
    assert run(snapshot(tables), "RC-007").exceptions


def test_historical_identity_overrides_current_status_only_at_effective_time(tables):
    event = {"id": "suspended", "employee_id": "e1", "is_active": False, "effective_at": T}
    tables["employee_identity_events"] = [
        event,
        event | {"id": "initial", "is_active": True, "effective_at": T.replace(day=1)},
        event | {"id": "restored", "is_active": True, "effective_at": T + timedelta(seconds=1)},
    ]
    result = run(snapshot(tables), "RC-020")
    assert [row["target_table"] for row in result.exceptions] == ["payments"]
    tables["employee_identity_events"].pop(1)
    assert run(snapshot(tables), "RC-020").not_evaluated
    tables["employee_identity_events"].append(event | {"id": "overlap"})
    with pytest.raises(ValueError, match="Conflicting identity"):
        snapshot(tables)
