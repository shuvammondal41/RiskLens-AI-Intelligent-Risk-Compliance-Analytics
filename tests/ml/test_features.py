from copy import deepcopy
from datetime import UTC, date, datetime
from decimal import Decimal

import numpy as np
import pytest

from ml.features import FEATURES, amount, build_features


def tables():
    return {
        "invoices": [
            {
                "id": "a",
                "invoice_date": date(2025, 1, 1),
                "vendor_id": "v",
                "department_id": "d",
                "gross_amount": "100.0000",
                "currency": "USD",
                "purchase_order_id": "po",
                "invoice_number": "a",
            },
            {
                "id": "b",
                "invoice_date": date(2025, 1, 2),
                "vendor_id": "v",
                "department_id": "d",
                "gross_amount": "200.0000",
                "currency": "USD",
                "purchase_order_id": "po",
                "invoice_number": "b",
            },
        ],
        "vendors": [{"id": "v", "onboarded_at": "2024-12-01T00:00:00+00:00"}],
        "purchase_orders": [
            {
                "id": "po",
                "ordered_at": "2024-12-30T09:00:00+00:00",
                "total_amount": "100.0000",
                "currency": "USD",
            }
        ],
        "payments": [{"id": "p", "executed_at": "2025-01-02T15:00:00+00:00", "currency": "USD"}],
        "payment_allocations": [{"payment_id": "p", "invoice_id": "a"}],
        "approval_records": [
            {
                "id": "ap",
                "invoice_id": "a",
                "decided_at": "2025-01-01T12:00:00+00:00",
                "decision": "approved",
            }
        ],
    }


def test_financial_history_is_strictly_prior_and_decimal():
    rows, x = build_features(tables())
    assert [r["id"] for r in rows] == ["a", "b"]
    assert x.shape == (2, len(FEATURES))
    assert x[1, FEATURES.index("vendor_amount_deviation")] == 1
    assert x[1, FEATURES.index("prior_approval_hours")] == 12
    assert np.isnan(x[1, FEATURES.index("prior_payment_delay_days")])
    assert amount("0.1000") + amount("0.2000") == Decimal("0.3000")


def test_future_changes_cannot_alter_past_features():
    source = tables()
    original = deepcopy(source)
    _, a = build_features(source)
    source["invoices"][1]["gross_amount"] = "999999.0000"
    source["payments"][0]["executed_at"] = "2026-01-01T12:00:00+00:00"
    source["approval_records"].append(
        {"invoice_id": "a", "decided_at": "2026-01-01T12:00:00+00:00", "decision": "approved"}
    )
    _, b = build_features(source)
    np.testing.assert_equal(a[0], b[0])
    _, again = build_features(original)
    np.testing.assert_equal(a, again)


def test_same_day_events_do_not_see_each_other_or_input_order():
    source = tables()
    source["invoices"][1]["invoice_date"] = date(2025, 1, 1)
    _, a = build_features(source)
    source["invoices"].reverse()
    _, b = build_features(source)
    np.testing.assert_equal(a, b)
    assert a[:, FEATURES.index("vendor_prior_count")].tolist() == [0, 0]


def test_outcomes_identifiers_and_labels_never_enter_feature_vector():
    source = tables()
    _, a = build_features(source)
    for row in source["invoices"]:
        row.update(
            scenario="fraud",
            label=1,
            status="rejected",
            updated_at=datetime(2026, 1, 1, tzinfo=UTC),
            invoice_number="changed",
        )
    _, b = build_features(source)
    np.testing.assert_equal(a, b)
    assert not any("label" in f or "id" == f or "status" in f for f in FEATURES)


def test_current_payment_and_approval_are_not_features():
    source = tables()
    _, a = build_features(source)
    source["payments"].append(
        {"id": "future", "executed_at": "2025-01-02T00:00:00+00:00", "currency": "USD"}
    )
    source["payment_allocations"].append({"payment_id": "future", "invoice_id": "b"})
    source["approval_records"].append(
        {"invoice_id": "b", "decided_at": "2025-01-02T00:00:00+00:00", "decision": "approved"}
    )
    _, b = build_features(source)
    np.testing.assert_equal(a, b)


def test_unknown_or_future_master_is_missing_not_backfilled():
    source = tables()
    source["vendors"][0]["onboarded_at"] = "2026-01-01T00:00:00+00:00"
    source["purchase_orders"][0]["ordered_at"] = "2026-01-01T00:00:00+00:00"
    _, x = build_features(source)
    assert np.isnan(x[:, FEATURES.index("vendor_age_days")]).all()
    assert x[:, FEATURES.index("missing_po")].tolist() == [1, 1]


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "1e16", float("nan"), 0.1, True])
def test_invalid_financial_values_rejected(bad):
    with pytest.raises(ValueError):
        amount(bad)


def test_currency_mixing_and_duplicate_ids_rejected():
    source = tables()
    source["invoices"][0]["currency"] = "EUR"
    with pytest.raises(ValueError, match="currency"):
        build_features(source)
    source = tables()
    source["invoices"][1]["id"] = "a"
    with pytest.raises(ValueError, match="Duplicate"):
        build_features(source)


def test_event_timestamps_require_explicit_offsets():
    source = tables()
    source["payments"][0]["executed_at"] = "2025-01-02T15:00:00"
    with pytest.raises(ValueError, match="offset"):
        build_features(source)


def test_unexecuted_and_undated_events_are_not_payment_or_approval_history():
    data = tables()
    data["payments"][0].update(status="cancelled", executed_at="2025-01-01T08:00:00+00:00")
    data["payments"].append({"id": "pending", "status": "pending", "executed_at": None})
    data["approval_records"][0]["decided_at"] = None
    _, x = build_features(data)
    assert np.isnan(x[1, FEATURES.index("prior_payment_delay_days")])
    assert np.isnan(x[1, FEATURES.index("prior_approval_hours")])


def test_arrival_evidence_uses_prior_events_and_invoice_lines_only():
    source = tables()
    source["invoices"][1].update(gross_amount="100", net_amount="200", due_date="2025-01-12")
    source["invoice_items"] = [{"invoice_id": "b", "line_amount": "180"}]
    source["purchase_orders"][0].update(
        requester_id="e", vendor_id="v", ordered_at="2024-12-31T23:00:00Z"
    )
    source["purchase_orders"].append(
        dict(source["purchase_orders"][0], id="next", ordered_at="2025-01-01T00:00:00Z")
    )
    source["goods_receipts"] = [
        {"purchase_order_id": "po", "kind": "receipt", "received_at": "2025-01-01T00:00:00Z"}
    ]
    _, x = build_features(source)
    assert x[:, FEATURES.index("prior_vendor_amount")].tolist() == [0, 1]
    assert x[:, FEATURES.index("prior_receipt_missing")].tolist() == [1, 0]
    assert x[:, FEATURES.index("other_orders_near_placement")].tolist() == [0, 1]
    assert x[1, FEATURES.index("net_line_variance")] == 0.1
    assert x[1, FEATURES.index("payment_terms_days")] == 10


def test_precision_floor_keeps_ties_and_records_unreachable_floor():
    from ml.metrics import operating_points

    points = operating_points(np.array([1, 1, 0, 1, 0]), np.array([0.9, 0.8, 0.8, 0.6, 0.6]))
    assert next(p for p in points if p["precision_floor"] == 0.7)["threshold"] == 0.9
    assert next(p for p in points if p["precision_floor"] == 0.5)["recall"] == 1
    tied = operating_points(np.array([0, 1]), np.array([1, 1]))
    assert [p["precision_floor"] for p in tied] == [0.5, None]
