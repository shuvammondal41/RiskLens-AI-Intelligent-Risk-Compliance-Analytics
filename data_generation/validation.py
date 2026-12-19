from collections import Counter
from decimal import Decimal

import pandas as pd

from data_generation.engine import Dataset

# Explicit source relationships only; labels/metadata never enter feature construction.
REFERENCES = {
    "employees": {"department_id": "departments"},
    "employee_identity_events": {"employee_id": "employees"},
    "vendor_status_events": {"vendor_id": "vendors", "actor_id": "employees"},
    "vendor_bank_account_history": {
        "vendor_id": "vendors",
        "changed_by_id": "employees",
        "approved_by_id": "employees",
    },
    "purchase_orders": {
        "vendor_id": "vendors",
        "requester_id": "employees",
        "department_id": "departments",
    },
    "purchase_order_items": {"purchase_order_id": "purchase_orders"},
    "goods_receipts": {"purchase_order_id": "purchase_orders", "received_by_id": "employees"},
    "goods_receipt_items": {
        "goods_receipt_id": "goods_receipts",
        "purchase_order_item_id": "purchase_order_items",
    },
    "invoices": {
        "vendor_id": "vendors",
        "purchase_order_id": "purchase_orders",
        "submitted_by_id": "employees",
        "department_id": "departments",
    },
    "invoice_items": {"invoice_id": "invoices", "purchase_order_item_id": "purchase_order_items"},
    "payments": {
        "vendor_id": "vendors",
        "bank_account_history_id": "vendor_bank_account_history",
        "created_by_id": "employees",
    },
    "payment_allocations": {"payment_id": "payments", "invoice_id": "invoices"},
    "expense_claims": {
        "employee_id": "employees",
        "department_id": "departments",
        "vendor_id": "vendors",
    },
    "approval_records": {
        "actor_id": "employees",
        "vendor_id": "vendors",
        "bank_account_history_id": "vendor_bank_account_history",
        "purchase_order_id": "purchase_orders",
        "invoice_id": "invoices",
        "payment_id": "payments",
        "expense_claim_id": "expense_claims",
    },
}
FEATURE_COLUMNS = (
    "net_amount",
    "tax_amount",
    "freight_amount",
    "gross_amount",
    "currency",
    "invoice_date",
    "due_date",
)
FORBIDDEN = {
    "scenario",
    "label",
    "labels",
    "is_anomaly",
    "anomaly_type",
    "ground_truth",
    "group_id",
}


def invoice_features(data: Dataset) -> pd.DataFrame:
    """Raw allowlisted features; invoice UUID index is an evaluation key, never a model column."""
    frame = pd.DataFrame(data.tables["invoices"])
    return frame.set_index("id").loc[:, list(FEATURE_COLUMNS)].copy()


def validate(data: Dataset) -> dict:
    errors: list[str] = []
    ids = {name: {row["id"] for row in rows} for name, rows in data.tables.items()}
    for table, rows in data.tables.items():
        if len(ids[table]) != len(rows):
            errors.append(f"{table}: duplicate application IDs")
        source_ids = [row["source_record_id"] for row in rows if "source_record_id" in row]
        if len(source_ids) != len(set(source_ids)):
            errors.append(f"{table}: duplicate source IDs")
        for row in rows:
            if FORBIDDEN.intersection(row):
                errors.append(f"{table}: ground-truth column in operational data")
                break
            if table != "departments" and row.get("dataset_id") != data.id:
                errors.append(f"{table}: wrong dataset scope")
                break
            for column, target in REFERENCES.get(table, {}).items():
                value = row.get(column)
                if value is not None and value not in ids[target]:
                    errors.append(f"{table}.{column}: orphan reference")
            for column in (
                "amount",
                "net_amount",
                "tax_amount",
                "freight_amount",
                "gross_amount",
                "total_amount",
                "quantity",
                "unit_price",
                "line_amount",
                "approval_limit",
                "authority_amount",
            ):
                value = row.get(column)
                if value is not None and (not isinstance(value, Decimal) or not value.is_finite()):
                    errors.append(f"{table}.{column}: non-Decimal/non-finite financial value")
    for label in data.labels:
        if label["entity_id"] not in ids.get(label["entity_table"], set()):
            errors.append("Ground-truth label references an absent record")
    targets = (
        "vendor_id",
        "bank_account_history_id",
        "purchase_order_id",
        "invoice_id",
        "payment_id",
        "expense_claim_id",
    )
    if any(
        sum(row[key] is not None for key in targets) != 1 for row in data.tables["approval_records"]
    ):
        errors.append("Approval must have exactly one target")
    if errors:
        return {
            "valid": False,
            "errors": errors[:100],
            "error_count": len(errors),
            "row_counts": {name: len(rows) for name, rows in data.tables.items()},
        }
    invoices = pd.DataFrame(data.tables["invoices"])
    if len(invoices) != data.config.transactions:
        errors.append("Invoice-header count differs from requested transaction target")
    if not (
        (invoices.net_amount + invoices.tax_amount + invoices.freight_amount)
        == invoices.gross_amount
    ).all():
        errors.append("Invoice header arithmetic does not reconcile")
    line_totals = pd.DataFrame(data.tables["invoice_items"]).groupby("invoice_id").line_amount.sum()
    joined = invoices.set_index("id").join(line_totals.rename("line_total"))
    actual_mismatches = set(joined.index[joined.net_amount != joined.line_total])
    expected_mismatches = {
        row["entity_id"]
        for row in data.labels
        if row["entity_table"] == "invoices" and row["scenario"] == "invoice_amount_mismatches"
    }
    if actual_mismatches != expected_mismatches:
        errors.append("Invoice-line mismatches do not match declared injection truth")
    for table in ("purchase_order_items", "invoice_items"):
        if any(
            (row["quantity"] * row["unit_price"]).quantize(Decimal("0.0001")) != row["line_amount"]
            for row in data.tables[table]
        ):
            errors.append(f"{table}: quantity/price arithmetic does not reconcile")
    po_totals = Counter()
    for row in data.tables["purchase_order_items"]:
        po_totals[row["purchase_order_id"]] += row["line_amount"]
    if any(po_totals[row["id"]] != row["total_amount"] for row in data.tables["purchase_orders"]):
        errors.append("Purchase-order lines do not reconcile")
    received = Counter()
    for row in data.tables["goods_receipt_items"]:
        received[row["purchase_order_item_id"]] += row["quantity"]
    missing_receipt_invoices = {
        row["entity_id"]
        for row in data.labels
        if row["entity_table"] == "invoices" and row["scenario"] == "missing_goods_receipts"
    }
    missing_items = {
        row["purchase_order_item_id"]
        for row in data.tables["invoice_items"]
        if row["invoice_id"] in missing_receipt_invoices
    }
    if any(
        received[row["id"]] != (Decimal(0) if row["id"] in missing_items else row["quantity"])
        for row in data.tables["purchase_order_items"]
    ):
        errors.append("Receipt quantities do not reconcile with declared missing-receipt cases")
    allocation_totals = Counter()
    for row in data.tables["payment_allocations"]:
        allocation_totals[row["payment_id"]] += row["amount"]
    if any(allocation_totals[row["id"]] != row["amount"] for row in data.tables["payments"]):
        errors.append("Payment allocation totals do not reconcile")
    feature_columns = list(invoice_features(data).columns)
    if set(feature_columns) != set(FEATURE_COLUMNS) or FORBIDDEN.intersection(feature_columns):
        errors.append("Feature allowlist violation")
    counts = Counter(row["scenario"] for row in data.labels)
    case_groups: dict[str, set[str]] = {}
    for row in data.labels:
        case_groups.setdefault(row["scenario"], set()).add(row["group_id"])
    affected = {row["entity_id"] for row in data.labels if row["entity_table"] == "invoices"}
    ordered_amounts = sorted(invoices.gross_amount)
    return {
        "valid": not errors,
        "errors": errors[:100],
        "error_count": len(errors),
        "row_counts": {table: len(rows) for table, rows in data.tables.items()},
        "invoice_headers": len(invoices),
        "unique_labelled_invoices": len(affected),
        "realized_invoice_anomaly_rate": len(affected) / len(invoices),
        "ground_truth_label_rows": len(data.labels),
        "label_rows_by_scenario": dict(sorted(counts.items())),
        "injection_case_counts": {
            kind: len(groups) for kind, groups in sorted(case_groups.items())
        },
        "expected_injected_line_mismatches": len(expected_mismatches),
        "amount_quantiles": {
            str(p): str(
                ordered_amounts[min(len(ordered_amounts) - 1, int(p * len(ordered_amounts)))]
            )
            for p in (0.5, 0.9, 0.99)
        },
        "monthly_invoice_counts": invoices.invoice_date.map(lambda day: day.strftime("%Y-%m"))
        .value_counts()
        .sort_index()
        .to_dict(),
        "feature_columns": feature_columns,
        "limitations": [
            "Labels describe injected cases; secondary control failures are not exhaustive.",
            "One currency/goods line; weekday calendar excludes public holidays.",
            "Master-data effects expand invoice labels; requested and realized rates differ.",
        ],
    }
