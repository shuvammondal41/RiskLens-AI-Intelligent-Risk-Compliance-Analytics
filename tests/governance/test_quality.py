from copy import deepcopy

import pytest

from app.modules.governance.quality import (
    FIELDS,
    RULES,
    Policy,
    authorize_upload,
    check_upload_scope,
    validate,
)

VENDOR = "00000000-0000-0000-0000-000000000001"
DEPT = "00000000-0000-0000-0000-000000000002"
PO = "00000000-0000-0000-0000-000000000003"
APPROVAL = "00000000-0000-0000-0000-000000000004"
INVOICE = "00000000-0000-0000-0000-000000000005"


@pytest.fixture
def invoice():
    return dict(
        zip(
            FIELDS,
            [
                "source-1",
                "INV-001",
                VENDOR,
                PO,
                APPROVAL,
                DEPT,
                "2025-12-01",
                "2025-12-31",
                "USD",
                "100.1234",
                "2.0001",
                "0.0001",
                "102.1236",
            ],
            strict=True,
        )
    )


@pytest.fixture
def reference(invoice):
    return {
        "vendors": {VENDOR: {}},
        "departments": [DEPT],
        "purchase_orders": {PO: {"vendor_id": VENDOR, "department_id": DEPT, "currency": "USD"}},
        "approvals": {APPROVAL: {"invoice_id": INVOICE, "decision": "approved"}},
        "invoices": {
            INVOICE: {"vendor_id": VENDOR, "department_id": DEPT, "invoice_number": "INV-001"}
        },
        "invoice_keys": [[VENDOR, "inv-001", "source-1"]],
    }


def run(rows, refs, **policy):
    return validate(rows, list(rows[0]), refs, Policy(as_of="2025-12-31", **policy))


@pytest.mark.parametrize("code", RULES)
def test_each_rule_accepts_valid_reference_case(code, invoice, reference):
    report = run([invoice], reference, enabled=(code,))
    assert report["score"] == "100.00"
    assert report["coverage_percent"] == "100.00"
    assert report["errors_detected"] == 0


@pytest.mark.parametrize(
    ("code", "field", "value"),
    [
        ("DQ-001", "extra", "unexpected"),
        ("DQ-002", "invoice_number", " "),
        ("DQ-003", "vendor_id", "not-uuid"),
        ("DQ-004", "invoice_date", "2025-02-29"),
        ("DQ-005", "gross_amount", "NaN"),
        ("DQ-006", "currency", "usd"),
        ("DQ-008", "source_record_id", "other-source"),
        ("DQ-009", "vendor_id", PO),
        ("DQ-010", "purchase_order_id", ""),
        ("DQ-011", "approval_id", ""),
        ("DQ-012", "currency", "EUR"),
        ("DQ-013", "department_id", VENDOR),
        ("DQ-014", "gross_amount", "102.1237"),
        ("DQ-015", "invoice_date", "2026-01-01"),
        ("DQ-016", "department_id", VENDOR),
        ("DQ-017", "due_date", "2025-11-30"),
        ("DQ-018", "invoice_number", "\t=HYPERLINK(1)"),
    ],
)
def test_rule_detects_invalid_record(code, field, value, invoice, reference):
    invoice[field] = value
    report = run([invoice], reference, enabled=(code,))
    assert report["rules"][code]["failed"] == 1
    assert report["rejected_records"] == 1
    assert report["score"] == "0.00"


def test_duplicate_records_flag_every_member_and_preserve_input(invoice, reference):
    rows = [invoice, deepcopy(invoice)]
    before = deepcopy(rows)
    report = run(rows, reference)
    assert report["rules"]["DQ-007"]["failed"] == 2
    assert report["rules"]["DQ-008"]["failed"] == 2
    assert report["rejected_records"] == 2
    assert rows == before


@pytest.mark.parametrize(
    "amount",
    [
        "Infinity",
        "-Infinity",
        "1e2",
        "0",
        "-1",
        "1.00001",
        "10000000000000000",
        " 100",
        "+100",
        "01.00",
    ],
)
def test_invalid_gross_money_lexemes(amount, invoice, reference):
    invoice["gross_amount"] = amount
    assert run([invoice], reference)["rules"]["DQ-005"]["failed"] == 1


def test_scores_equal_weight_dimensions_and_show_coverage(invoice, reference):
    invoice["invoice_date"] = "bad-date"
    invoice["tax_amount"] = ""
    report = run([invoice], reference, enabled=("DQ-002", "DQ-004", "DQ-015"))
    assert report["score"] == "0.00"
    assert report["coverage_percent"] == "66.67"
    assert report["rules"]["DQ-015"]["not_evaluated"] == 1
    none = run([invoice], reference, enabled=("DQ-015",))
    assert none["score"] is None and none["coverage_percent"] == "0.00"


def test_dimension_weights_not_rule_count(invoice, reference):
    invoice["invoice_date"] = "bad"
    report = run([invoice], reference, enabled=("DQ-004", "DQ-006", "DQ-002"))
    assert report["dimensions"]["validity"]["score"] == "50.00"
    assert report["score"] == "75.00"


def test_boundaries_decimal_and_age(invoice, reference):
    invoice["gross_amount"] = "102.1237"
    invoice["invoice_date"] = "2024-12-30"
    report = run([invoice], reference, amount_tolerance="0.0001", max_age_days=366)
    assert report["rules"]["DQ-014"]["passed"] == 1
    assert report["rules"]["DQ-015"]["passed"] == 1
    report = run([invoice], reference, amount_tolerance="0.0000", max_age_days=365)
    assert report["rules"]["DQ-014"]["failed"] == 1
    assert report["rules"]["DQ-015"]["failed"] == 1


@pytest.mark.parametrize(
    "config",
    [
        {"enabled": ()},
        {"enabled": ("DQ-001", "DQ-001")},
        {"enabled": ("unknown",)},
        {"currencies": ("usd",)},
        {"max_age_days": -1},
        {"max_age_days": True},
        {"amount_tolerance": "NaN"},
        {"amount_tolerance": "100.01"},
    ],
)
def test_bad_policy_rejected(config):
    with pytest.raises(ValueError):
        Policy(as_of="2025-12-31", **config)


@pytest.mark.parametrize("role", ["viewer", "auditor", "", "owner"])
def test_unauthorized_uploads(role):
    with pytest.raises(PermissionError):
        authorize_upload(role)


def test_department_scope_and_unknown_reference_coverage(invoice, reference):
    authorize_upload("analyst")
    check_upload_scope([invoice], DEPT)
    with pytest.raises(PermissionError):
        check_upload_scope([invoice], VENDOR)
    reference["purchase_orders"] = {}
    report = run([invoice], reference)
    assert report["rules"]["DQ-010"]["failed"] == 1
    assert report["rules"]["DQ-012"]["not_evaluated"] == 1
    assert report["rules"]["DQ-013"]["not_evaluated"] == 1


def test_reference_hash_and_deterministic_results(invoice, reference):
    before = deepcopy(reference)
    first, second = run([invoice], reference), run([invoice], reference)
    first.pop("duration_seconds")
    second.pop("duration_seconds")
    assert first == second and reference == before


def test_review_independence():
    from app.modules.governance.quality import authorize_review

    authorize_review("auditor", "reviewer", "uploader", "requester")
    for role, identity in (
        ("admin", "reviewer"),
        ("auditor", "uploader"),
        ("auditor", "requester"),
    ):
        with pytest.raises(PermissionError):
            authorize_review(role, identity, "uploader", "requester")


def test_duplicate_comparison_normalizes_without_rewriting(invoice, reference):
    second = {**invoice, "source_record_id": "second", "invoice_number": " inv-001 "}
    report = run([invoice, second], reference)
    assert report["rules"]["DQ-008"]["failed"] == 2
    assert second["invoice_number"] == " inv-001 "


def test_equivalent_policy_has_canonical_provenance(invoice, reference):
    first = run(
        [invoice],
        reference,
        enabled=("DQ-014", "DQ-006"),
        currencies=("USD", "EUR", "USD"),
        amount_tolerance="0",
    )
    second = run(
        [invoice],
        reference,
        enabled=("DQ-006", "DQ-014"),
        currencies=("EUR", "USD"),
        amount_tolerance="0.0000",
    )
    first.pop("duration_seconds")
    second.pop("duration_seconds")
    assert first == second
