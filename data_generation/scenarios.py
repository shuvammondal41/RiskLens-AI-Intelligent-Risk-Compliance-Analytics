from datetime import timedelta
from decimal import Decimal

import numpy as np

from data_generation.config import MASTER_SCENARIOS, PAIRED_SCENARIOS, SCENARIOS
from data_generation.engine import Dataset, add_payment, at, business_day, money


def inject(data: Dataset, rng: np.random.Generator) -> None:
    employees = {row["id"]: row for row in data.tables["employees"]}
    banks = {row["vendor_id"]: row for row in data.tables["vendor_bank_account_history"]}
    removed: dict[str, set[str]] = {name: set() for name in data.tables}
    order = iter(rng.permutation(len(data.workflows)).tolist())

    def mark(flow: dict, kind: str, group: str) -> None:
        data.label("invoices", flow["invoice"], kind, group)

    def manager(flow: dict) -> dict:
        return employees[data.managers[flow["invoice"]["department_id"]]]

    def ensure_payment(flow: dict) -> dict:
        if not flow["payments"]:
            add_payment(
                data,
                flow,
                flow["invoice"]["gross_amount"],
                at(business_day(flow["invoice"]["invoice_date"], 2), 15),
                manager(flow),
            )
        return flow["payments"][0]

    def set_amount(flow: dict, amount: Decimal) -> None:
        old = flow["invoice"]["gross_amount"]
        flow["invoice"].update(net_amount=amount, gross_amount=amount)
        flow["po"]["total_amount"] = amount
        for line in (flow["line"], flow["po_line"]):
            line.update(quantity=Decimal(1), unit_price=amount, line_amount=amount)
        parts = flow["receipt_items"]
        for row in parts:
            row["quantity"] = Decimal(1) / len(parts)
        for payment, allocation in zip(flow["payments"], flow["allocations"], strict=True):
            paid = (payment["amount"] * amount / old).quantize(Decimal("0.0001"))
            payment["amount"] = allocation["amount"] = paid

    def set_vendor(flow: dict, vendor_id: str) -> None:
        flow["invoice"]["vendor_id"] = flow["po"]["vendor_id"] = vendor_id
        flow["bank"] = banks[vendor_id]
        for payment in flow["payments"]:
            payment.update(
                vendor_id=vendor_id,
                bank_account_history_id=banks[vendor_id]["id"],
                account_token=banks[vendor_id]["account_token"],
            )

    # Master-data anomalies affect all associated invoices; report realized prevalence explicitly.
    vendors = data.tables["vendors"]
    inactive = rng.choice(len(vendors), data.config.count("inactive_vendors"), replace=False)
    for index in inactive:
        vendor = vendors[int(index)]
        vendor["status"] = "inactive"
        data.emit(
            "vendor_status_events",
            vendor_id=vendor["id"],
            status="inactive",
            effective_at=at(data.config.start, 0),
            actor_id=data.tables["employees"][0]["id"],
        )
        data.label("vendors", vendor, "inactive_vendors", vendor["id"])
    count = data.config.count("shared_bank_accounts")
    pairs = rng.choice(len(vendors), count * 2, replace=False).reshape(-1, 2)
    shared_groups = {}
    for left, right in pairs:
        a, b = vendors[int(left)], vendors[int(right)]
        banks[b["id"]]["account_token"] = banks[a["id"]]["account_token"]
        for vendor in (a, b):
            shared_groups[vendor["id"]] = a["id"]
            data.label("vendors", vendor, "shared_bank_accounts", a["id"])
            data.label(
                "vendor_bank_account_history", banks[vendor["id"]], "shared_bank_accounts", a["id"]
            )
    inactive_ids = {vendors[int(i)]["id"] for i in inactive}
    shared_ids = {vendors[int(i)]["id"] for pair in pairs for i in pair}
    # Label master-data effects after mutations to follow final vendor links.
    for kind in SCENARIOS:
        if kind in MASTER_SCENARIOS:
            continue
        for _ in range(data.config.count(kind)):
            flow = data.workflows[next(order)]
            other = data.workflows[next(order)] if kind in PAIRED_SCENARIOS else None
            invoice = flow["invoice"]
            group = invoice["id"]
            mark(flow, kind, group)
            if kind == "duplicate_invoices":
                assert other is not None
                set_vendor(other, invoice["vendor_id"])
                set_amount(other, invoice["gross_amount"])
                other["invoice"]["invoice_number"] = invoice["invoice_number"]
                mark(other, kind, group)
            elif kind == "duplicate_payments":
                payment = ensure_payment(flow)
                duplicate = add_payment(
                    data, flow, payment["amount"], payment["executed_at"], manager(flow)
                )
                duplicate["payment_reference"] = payment["payment_reference"]
                for row in (payment, duplicate):
                    data.label("payments", row, kind, group)
            elif kind == "missing_purchase_orders":
                invoice["purchase_order_id"] = flow["line"]["purchase_order_item_id"] = None
                for table, rows in (
                    ("purchase_orders", [flow["po"]]),
                    ("purchase_order_items", [flow["po_line"]]),
                    ("approval_records", [flow["po_approval"]]),
                    ("goods_receipts", flow["receipts"]),
                    ("goods_receipt_items", flow["receipt_items"]),
                ):
                    removed[table].update(row["id"] for row in rows)
            elif kind == "missing_goods_receipts":
                removed["goods_receipts"].update(row["id"] for row in flow["receipts"])
                removed["goods_receipt_items"].update(row["id"] for row in flow["receipt_items"])
            elif kind == "invoice_amount_mismatches":
                invoice["net_amount"] += money(12345)
                invoice["gross_amount"] += money(12345)
            elif kind == "unauthorized_approvals":
                actor = next(row for row in employees.values() if not row["is_active"])
                flow["approval"].update(
                    actor_id=actor["id"], authority_amount=actor["approval_limit"]
                )
                data.label("approval_records", flow["approval"], kind, group)
            elif kind == "segregation_of_duties":
                set_amount(flow, money(10000))
                actor = employees[invoice["submitted_by_id"]]
                flow["approval"].update(
                    actor_id=actor["id"], authority_amount=actor["approval_limit"]
                )
                data.label("approval_records", flow["approval"], kind, group)
            elif kind == "approval_threshold_violations":
                set_amount(flow, money(1_000_001))
                actor = next(
                    row
                    for row in employees.values()
                    if row["is_active"]
                    and row["approval_limit"] == Decimal(10_000)
                    and row["id"] != invoice["submitted_by_id"]
                )
                flow["approval"].update(
                    actor_id=actor["id"], authority_amount=actor["approval_limit"]
                )
                data.label("approval_records", flow["approval"], kind, group)
            elif kind == "split_purchases":
                assert other is not None
                set_vendor(other, invoice["vendor_id"])
                other["invoice"].update(
                    department_id=invoice["department_id"],
                    submitted_by_id=invoice["submitted_by_id"],
                    invoice_date=invoice["invoice_date"],
                    due_date=invoice["due_date"],
                )
                other["po"].update(
                    requester_id=flow["po"]["requester_id"],
                    department_id=flow["po"]["department_id"],
                    ordered_at=flow["po"]["ordered_at"] + timedelta(minutes=15),
                )
                other["po_approval"]["decided_at"] = flow["po_approval"]["decided_at"] + timedelta(
                    minutes=15
                )
                other["approval"]["decided_at"] = flow["approval"]["decided_at"] + timedelta(
                    minutes=15
                )
                for row in other["receipts"]:
                    row["received_at"] = at(business_day(invoice["invoice_date"], -1), 14)
                for row, approval in zip(
                    other["payments"], other["payment_approvals"], strict=True
                ):
                    row["executed_at"] = at(business_day(invoice["invoice_date"], 2), 15)
                    approval["decided_at"] = row["executed_at"] - timedelta(minutes=30)
                for item in (flow, other):
                    set_amount(item, money(600_000))
                    mark(item, kind, group)
                    data.label("purchase_orders", item["po"], kind, group)
            elif kind == "suspicious_amounts":
                set_amount(flow, money(999_999_999))
                cfo = data.tables["employees"][0]
                for approval in [flow["po_approval"], flow["approval"], *flow["payment_approvals"]]:
                    approval.update(actor_id=cfo["id"], authority_amount=cfo["approval_limit"])
            else:
                payment = ensure_payment(flow)
                if kind == "weekend_payments":
                    saturday = invoice["invoice_date"] + timedelta(
                        days=(5 - invoice["invoice_date"].weekday()) % 7
                    )
                    payment["executed_at"] = at(saturday, 15)
                elif kind == "after_hours_payments":
                    payment["executed_at"] = payment["executed_at"].replace(hour=23, minute=30)
                elif kind == "payments_before_approval":
                    payment["executed_at"] = flow["approval"]["decided_at"] - timedelta(hours=1)
                elif kind == "unapproved_bank_changes":
                    bank = data.emit(
                        "vendor_bank_account_history",
                        vendor_id=invoice["vendor_id"],
                        account_token=f"synthetic-{payment['id']}",
                        valid_from=payment["executed_at"] - timedelta(days=1),
                        changed_by_id=invoice["submitted_by_id"],
                    )
                    payment.update(
                        bank_account_history_id=bank["id"], account_token=bank["account_token"]
                    )
                    data.label("vendor_bank_account_history", bank, kind, group)
                flow["payment_approvals"][0]["decided_at"] = payment["executed_at"] - timedelta(
                    minutes=30
                )
                data.label("payments", payment, kind, group)
    for flow in data.workflows:
        invoice = flow["invoice"]
        vendor_id = invoice["vendor_id"]
        for kind, affected in (
            ("inactive_vendors", inactive_ids),
            ("shared_bank_accounts", shared_ids),
        ):
            if vendor_id in affected:
                data.label(
                    "invoices",
                    invoice,
                    kind,
                    shared_groups[vendor_id] if kind == "shared_bank_accounts" else vendor_id,
                )
        # Shared primary-bank tokens must also reach the recorded payment destination.
        for payment in flow["payments"]:
            if payment["bank_account_history_id"] == banks[vendor_id]["id"]:
                payment["account_token"] = banks[vendor_id]["account_token"]
    for table, ids in removed.items():
        if ids:
            data.tables[table] = [row for row in data.tables[table] if row["id"] not in ids]
