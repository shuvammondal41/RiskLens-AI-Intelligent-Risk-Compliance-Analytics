"""Point-in-effective-time invoice-arrival features; labels are never accepted."""

from bisect import bisect_left, bisect_right
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import groupby
from math import log1p
from typing import Any

import numpy as np

FEATURES = (
    "log_amount",
    "vendor_amount_deviation",
    "vendor_prior_count",
    "vendor_count_30d",
    "department_amount_deviation",
    "vendor_age_days",
    "days_since_vendor_invoice",
    "prior_payment_delay_days",
    "prior_approval_hours",
    "po_relative_difference",
    "missing_po",
    "month_sin",
    "month_cos",
    "invoice_weekday",
    "missing_payment_history",
    "missing_approval_history",
    "missing_vendor_history",
    "prior_vendor_amount",
    "net_line_variance",
    "prior_receipt_missing",
    "other_orders_near_placement",
    "payment_terms_days",
)
VERSION = "1.1.0"


def stamp(value: Any) -> Any:
    if isinstance(value, datetime):
        result = value
    else:
        result = datetime.fromisoformat(str(value))
    if result.tzinfo is None:
        if isinstance(value, datetime) or len(str(value)) != 10:
            raise ValueError("Event timestamps must include UTC offset")
        result = result.replace(tzinfo=UTC)
    return result.astimezone(UTC)


def amount(value: Any) -> Any:
    if isinstance(value, (float, bool)):
        raise ValueError("Financial values must be decimal strings or Decimal")
    result = Decimal(str(value))
    if not result.is_finite() or abs(result) >= Decimal("1e16"):
        raise ValueError("Invalid financial observation")
    return result


def arrival(invoice: Any) -> Any:
    return stamp(str(invoice["invoice_date"])[:10])


def build_features(tables: Any, currency: Any = "USD") -> Any:
    """Same-day invoices see only strictly earlier days, never each other or outcomes."""
    # shortcut: effective dates approximate availability; require bitemporal history for live use.
    invoices = sorted(tables["invoices"], key=lambda r: (arrival(r), str(r["id"])))
    if len({str(r["id"]) for r in invoices}) != len(invoices):
        raise ValueError("Duplicate invoice IDs")
    if any(r["currency"] != currency for r in invoices):
        raise ValueError("Use one currency per model; no implicit FX conversion")
    by_id = {str(r["id"]): r for r in invoices}
    vendors = {str(r["id"]): r for r in tables.get("vendors", [])}
    orders = {str(r["id"]): r for r in tables.get("purchase_orders", [])}
    # These are invoice header/line observations and dated procurement evidence.
    line_totals: defaultdict[str, Decimal] = defaultdict(Decimal)
    for line in tables.get("invoice_items", []):
        line_totals[str(line["invoice_id"])] += amount(line["line_amount"])
    first_receipt: dict[str, datetime] = {}
    for receipt in tables.get("goods_receipts", []):
        if receipt["kind"] == "receipt":
            key = str(receipt["purchase_order_id"])
            event = stamp(receipt["received_at"])
            first_receipt[key] = min(first_receipt.get(key, event), event)
    placements: defaultdict[tuple[str, str], list[datetime]] = defaultdict(list)
    for order in orders.values():
        if order["currency"] == currency and order.get("requester_id") and order.get("vendor_id"):
            placements[str(order["vendor_id"]), str(order["requester_id"])].append(
                stamp(order["ordered_at"])
            )
    for dates in placements.values():
        dates.sort()
    seen_amounts: set[tuple[str, Decimal]] = set()
    allocations = defaultdict(list)
    for row in tables.get("payment_allocations", []):
        allocations[str(row["payment_id"])].append(str(row["invoice_id"]))
    events = []
    for row in tables.get("payments", []):
        if row.get("status", "executed") != "executed" or not row.get("executed_at"):
            continue
        when = stamp(row["executed_at"])
        if row["currency"] != currency:
            continue
        for iid in set(allocations[str(row["id"])]):
            if iid in by_id and arrival(by_id[iid]) < when:
                events.append((when, "payment", iid))
    for row in tables.get("approval_records", []):
        iid = str(row.get("invoice_id", ""))
        if iid in by_id and row.get("decision") == "approved" and row.get("decided_at"):
            when = stamp(row["decided_at"])
            if arrival(by_id[iid]) <= when:
                events.append((when, "approval", iid))
    events.sort()
    cursor = 0
    vendor_history: dict[str, tuple[int, Decimal]] = {}
    department_history: dict[str, tuple[int, Decimal]] = {}
    recent: defaultdict[str, deque[datetime]] = defaultdict(deque)
    last: dict[str, datetime] = {}
    payment_history: dict[str, tuple[int, Decimal]] = {}
    approval_history: dict[str, tuple[int, Decimal]] = {}
    output = []

    def update(store: Any, key: Any, value: Any) -> Any:
        count, total = store.get(key, (0, Decimal(0)))
        store[key] = count + 1, total + value

    def mean(store: Any, key: Any) -> Any:
        count, total = store.get(key, (0, Decimal(0)))
        return total / count if count else None

    for when, daily_rows in groupby(invoices, arrival):
        daily = list(daily_rows)
        while cursor < len(events) and events[cursor][0] < when:
            event_time, kind, iid = events[cursor]
            source = by_id[iid]
            hours = Decimal(str((event_time - arrival(source)).total_seconds())) / Decimal(3600)
            update(
                payment_history if kind == "payment" else approval_history,
                str(source["vendor_id"]),
                hours / 24 if kind == "payment" else hours,
            )
            cursor += 1
        for row in daily:
            vendor, department = str(row["vendor_id"]), str(row["department_id"])
            raw = amount(row["gross_amount"])
            magnitude = abs(raw)
            vendor_mean, department_mean = (
                mean(vendor_history, vendor),
                mean(department_history, department),
            )
            queue = recent[vendor]
            while queue and queue[0] < when - timedelta(days=30):
                queue.popleft()
            po = orders.get(str(row.get("purchase_order_id")))
            if po and (stamp(po["ordered_at"]) >= when or po["currency"] != currency):
                po = None
            po_amount = amount(po["total_amount"]) if po else None
            master = vendors.get(vendor)
            onboard = stamp(master["onboarded_at"]) if master else None
            pay, approve = mean(payment_history, vendor), mean(approval_history, vendor)
            phase = 2 * np.pi * when.month / 12
            total = line_totals.get(str(row["id"]))
            net = amount(row["net_amount"]) if row.get("net_amount") is not None else None
            neighbors = np.nan
            if po and po.get("requester_id") and str(po.get("vendor_id")) == vendor:
                placed = stamp(po["ordered_at"])
                dates = placements[vendor, str(po["requester_id"])]
                # +/-24h around order, truncated strictly before invoice arrival.
                end = min(bisect_left(dates, when), bisect_right(dates, placed + timedelta(days=1)))
                neighbors = float(end - bisect_left(dates, placed - timedelta(days=1)) - 1)
            values = [
                log1p(float(magnitude)),
                float((magnitude - vendor_mean) / max(abs(vendor_mean), Decimal(1)))
                if vendor_mean is not None
                else np.nan,
                vendor_history.get(vendor, (0, 0))[0],
                len(queue),
                float((magnitude - department_mean) / max(abs(department_mean), Decimal(1)))
                if department_mean is not None
                else np.nan,
                (when - onboard).total_seconds() / 86400 if onboard and onboard <= when else np.nan,
                (when - last[vendor]).total_seconds() / 86400 if vendor in last else np.nan,
                float(pay) if pay is not None else np.nan,
                float(approve) if approve is not None else np.nan,
                float((raw - po_amount) / max(abs(po_amount), Decimal(1)))
                if po_amount is not None
                else np.nan,
                int(po is None),
                np.sin(phase),
                np.cos(phase),
                when.weekday(),
                int(pay is None),
                int(approve is None),
                int(vendor_mean is None),
                int((vendor, raw) in seen_amounts),
                float(abs(net - total) / max(abs(net), Decimal(1)))
                if net is not None and total is not None
                else np.nan,
                int(first_receipt.get(str(po["id"]), when) >= when) if po else np.nan,
                neighbors,
                (stamp(row["due_date"]) - when).days if row.get("due_date") else np.nan,
            ]
            output.append(values)
        for row in daily:
            vendor, department = str(row["vendor_id"]), str(row["department_id"])
            magnitude = abs(amount(row["gross_amount"]))
            update(vendor_history, vendor, magnitude)
            update(department_history, department, magnitude)
            seen_amounts.add((vendor, amount(row["gross_amount"])))
            recent[vendor].append(when)
            last[vendor] = when
    return invoices, np.asarray(output, dtype=np.float64)
