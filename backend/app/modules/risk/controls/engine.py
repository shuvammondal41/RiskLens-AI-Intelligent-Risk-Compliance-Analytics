from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from time import perf_counter
from typing import Any
from zoneinfo import ZoneInfo

from .registry import REGISTRY

VERSION = "1.0.0"
ZERO = Decimal(0)


def decimal(value: Decimal | str | int) -> Decimal:
    if isinstance(value, (float, bool)):
        raise ValueError("Financial inputs must use Decimal or decimal strings")
    result = Decimal(value)
    if not result.is_finite():
        raise ValueError("Non-finite financial input")
    return result


def stamp(value: datetime | str) -> datetime:
    result = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    if result.tzinfo is None:
        raise ValueError("UTC-aware timestamp required")
    return result.astimezone(UTC)


def day(value: datetime | date | str) -> date:
    if isinstance(value, datetime):
        return stamp(value).date()
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def group(rows: list[dict[str, Any]], key: str) -> dict[Any, list[dict[str, Any]]]:
    output: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        output[row.get(key)].append(row)
    return output


@dataclass(frozen=True)
class Scope:
    start: date
    end: date
    as_of: datetime
    department_id: str | None = None

    def __post_init__(self) -> None:
        if self.start > self.end or stamp(self.as_of).date() < self.end:
            raise ValueError("Invalid date window/as-of")


@dataclass
class Result:
    code: str
    exceptions: list[dict[str, Any]] = field(default_factory=list)
    not_evaluated: list[dict[str, Any]] = field(default_factory=list)
    records_processed: int = 0
    duration_seconds: float = 0
    parameters: dict[str, Any] = field(default_factory=dict)

    def payload(self) -> dict[str, Any]:
        return asdict(self)


class Snapshot:
    """Read-only operational context; labels are deliberately not accepted by this interface."""

    def __init__(self, tables: dict[str, list[dict[str, Any]]], scope: Scope) -> None:
        self.scope = scope
        if scope.department_id:
            tables = dict(tables)
            for name in ("invoices", "purchase_orders", "expense_claims"):
                tables[name] = [
                    r
                    for r in tables.get(name, [])
                    if str(r.get("department_id")) == scope.department_id
                ]
            invoice_ids = {r["id"] for r in tables["invoices"]}
            allocations = group(tables.get("payment_allocations", []), "payment_id")
            tables["payments"] = [
                r
                for r in tables.get("payments", [])
                if allocations[r["id"]]
                and all(a["invoice_id"] in invoice_ids for a in allocations[r["id"]])
            ]
            payment_ids = {r["id"] for r in tables["payments"]}
            tables["payment_allocations"] = [
                a for a in tables.get("payment_allocations", []) if a["payment_id"] in payment_ids
            ]
        self.tables = tables
        self.index = {name: {str(r["id"]): r for r in rows} for name, rows in tables.items()}
        if any(len(self.index[name]) != len(rows) for name, rows in tables.items()):
            raise ValueError("Duplicate source IDs")
        self.approvals: dict[tuple[str, Any], list[dict[str, Any]]] = defaultdict(list)
        for a in tables.get("approval_records", []):
            if a.get("decided_at") and stamp(a["decided_at"]) <= scope.as_of:
                for key in ("invoice_id", "payment_id", "purchase_order_id", "expense_claim_id"):
                    if a.get(key):
                        self.approvals[(key, a[key])].append(a)
        self.lines = group(tables.get("invoice_items", []), "invoice_id")
        self.po_lines = group(tables.get("purchase_order_items", []), "purchase_order_id")
        self.allocations = group(tables.get("payment_allocations", []), "payment_id")
        self.status = group(tables.get("vendor_status_events", []), "vendor_id")
        self.identity_events = group(tables.get("employee_identity_events", []), "employee_id")
        for changes in self.identity_events.values():
            changes.sort(key=lambda e: stamp(e["effective_at"]), reverse=True)
            if len({stamp(e["effective_at"]) for e in changes}) != len(changes):
                raise ValueError("Conflicting identity events")
        self.banks = group(tables.get("vendor_bank_account_history", []), "account_token")
        self.received: dict[Any, Decimal] = defaultdict(lambda: ZERO)
        for line in tables.get("goods_receipt_items", []):
            receipt = self.get("goods_receipts", line["goods_receipt_id"])
            if receipt and stamp(receipt["received_at"]) <= scope.as_of:
                self.received[line["purchase_order_item_id"]] += decimal(line["quantity"]) * (
                    -1 if receipt["kind"] == "return" else 1
                )
        self.billed: dict[Any, Decimal] = defaultdict(lambda: ZERO)
        for invoice in tables.get("invoices", []):
            if (
                self.lines
                and invoice.get("status") == "posted"
                and day(invoice["invoice_date"]) <= scope.as_of.date()
            ):
                for line in self.lines.get(invoice["id"], []):
                    self.billed[line.get("purchase_order_item_id")] += decimal(line["quantity"])

    def get(self, table: str, key: Any) -> dict[str, Any] | None:
        return self.index.get(table, {}).get(str(key))

    def require(self, table: str, key: Any) -> dict[str, Any]:
        """A missing mandatory reference is corrupt input, never a zero financial amount."""
        row = self.get(table, key)
        if row is None:
            raise ValueError("Snapshot is missing a required referenced record")
        return row

    def eligible(self, table: str) -> list[dict[str, Any]]:
        time_fields = {
            "invoices": "invoice_date",
            "payments": "executed_at",
            "purchase_orders": "ordered_at",
            "expense_claims": "expense_date",
        }
        statuses = {"invoices": "posted", "payments": "executed", "purchase_orders": "approved"}
        output: list[dict[str, Any]] = []
        time_field = time_fields.get(table)
        if time_field is None:
            return output
        for row in self.tables.get(table, []):
            if table in statuses and row.get("status") != statuses[table]:
                continue
            value = row.get(time_field)
            if not value or not self.scope.start <= day(value) <= self.scope.end:
                continue
            if isinstance(value, datetime) and stamp(value) > self.scope.as_of:
                continue
            departments = {row.get("department_id")}
            if table == "payments":
                departments = {
                    invoice["department_id"]
                    for a in self.allocations[row["id"]]
                    if (invoice := self.get("invoices", a["invoice_id"])) is not None
                }
            if self.scope.department_id and self.scope.department_id not in departments:
                continue
            output.append(row)
        return sorted(output, key=lambda r: str(r["id"]))

    def access_at(self, employee_id: str, when: datetime) -> dict[str, Any] | None:
        return next(
            (
                e
                for e in self.identity_events.get(employee_id, [])
                if stamp(e["effective_at"]) <= when
            ),
            None,
        )

    def approved(self, kind: str, key: str, before: datetime | None = None) -> list[dict[str, Any]]:
        values = [
            a
            for a in self.approvals[(kind, key)]
            if a.get("decided_at") and (before is None or stamp(a["decided_at"]) <= before)
        ]
        if not values:
            return []
        # A later rejection supersedes earlier authority; simultaneous decisions are all evidence.
        latest = max(stamp(a["decided_at"]) for a in values)
        return [
            a for a in values if stamp(a["decided_at"]) == latest and a["decision"] == "approved"
        ]


def parameters(code: str, overrides: dict[str, Any]) -> dict[str, Any]:
    defaults = REGISTRY[code].parameters
    if set(overrides) - set(defaults):
        raise ValueError("Unknown control parameter")
    values = defaults | overrides
    for key in ("amount_tolerance", "quantity_tolerance", "threshold", "monthly_limit"):
        if key in values:
            amount = decimal(values[key])
            if amount < 0 or (key in {"threshold", "monthly_limit"} and amount == 0):
                raise ValueError("Invalid policy amount")
            values[key] = str(amount)
    for key in ("start_hour", "end_hour", "window_days"):
        if key in values and (type(values[key]) is not int or not 0 <= values[key] <= 24):
            raise ValueError("Invalid hour/window")
    if "end_hour" in values and values["start_hour"] >= values["end_hour"]:
        raise ValueError("Business hours must increase")
    if "weekend_days" in values and (
        not isinstance(values["weekend_days"], list)
        or not values["weekend_days"]
        or any(type(d) is not int or d not in range(7) for d in values["weekend_days"])
    ):
        raise ValueError("Invalid weekend days")
    if "required_fields" in values and (
        not isinstance(values["required_fields"], list)
        or not values["required_fields"]
        or any(not isinstance(x, str) for x in values["required_fields"])
        or not set(values["required_fields"])
        <= {"invoice_number", "submitted_by_id", "vendor_id", "currency"}
    ):
        raise ValueError("Invalid mandatory fields")
    return values


def run(snapshot: Snapshot, code: str, overrides: dict[str, Any] | None = None) -> Result:
    started = perf_counter()
    control = REGISTRY[code]
    p = parameters(code, overrides or {})
    result = Result(code, parameters=p)
    s = snapshot
    table = (
        "invoices"
        if code in {"RC-001", "RC-003", "RC-004", "RC-005", "RC-006", "RC-016"}
        else "payments"
    )
    if code == "RC-010":
        table = "purchase_orders"
    elif code == "RC-018":
        table = "expense_claims"
    elif code in {"RC-012", "RC-013"}:
        table = "vendors"
    if table == "vendors":
        vendor_ids = {i["vendor_id"] for i in s.eligible("invoices")}
        rows = sorted(
            (v for v in s.tables.get("vendors", []) if v["id"] in vendor_ids),
            key=lambda r: str(r["id"]),
        )
        populations = {table: rows}
    elif code == "RC-020":
        populations = {
            name: s.eligible(name)
            for name in ("payments", "invoices", "purchase_orders", "expense_claims")
        }
    else:
        populations = {table: s.eligible(table)}
    result.records_processed = sum(len(population) for population in populations.values())

    def emit(row: dict[str, Any], details: dict[str, Any], unknown: bool = False) -> None:
        item = {"target_table": table, "target_id": str(row["id"]), "details": details}
        if unknown:
            result.not_evaluated.append(item)
        else:
            item |= {
                "conclusion": control.conclusion,
                "severity": control.severity,
                "result_key": sha256(f"{code}:{table}:{row['id']}".encode()).hexdigest(),
            }
            result.exceptions.append(item)

    duplicate_index: dict[tuple[Any, str, Any, Decimal], list[str]] = defaultdict(list)
    if code in {"RC-001", "RC-002"}:
        source = s.tables.get(table, [])
        for r in source:
            field = "invoice_number" if table == "invoices" else "payment_reference"
            when = r.get("invoice_date") if table == "invoices" else r.get("executed_at")
            if (
                when
                and day(when) <= s.scope.as_of.date()
                and (not isinstance(when, datetime) or stamp(when) <= s.scope.as_of)
                and r.get("status") in {"posted", "executed"}
            ):
                key = (
                    r["vendor_id"],
                    str(r.get(field, "")).strip().casefold(),
                    r["currency"],
                    decimal(r["gross_amount" if table == "invoices" else "amount"]),
                )
                if key[1]:
                    duplicate_index[key].append(str(r["id"]))

    def split_key(order: dict[str, Any]) -> tuple[Any, ...]:
        return (
            order["vendor_id"],
            order["requester_id"],
            order["department_id"],
            order["currency"],
        )

    split_groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    if code == "RC-010":
        threshold = decimal(p["threshold"])
        for order in s.tables.get("purchase_orders", []):
            if (
                order["status"] == "approved"
                and stamp(order["ordered_at"]) <= s.scope.as_of
                and ZERO < decimal(order["total_amount"]) < threshold
            ):
                split_groups[split_key(order)].append(order)
    expense_groups: dict[tuple[Any, str, Any], list[dict[str, Any]]] = defaultdict(list)
    if code == "RC-018":
        for r in s.tables.get("expense_claims", []):
            if (
                r.get("status") in {"submitted", "approved", "paid"}
                and day(r["expense_date"]) <= s.scope.as_of.date()
            ):
                expense_groups[
                    (r["employee_id"], day(r["expense_date"]).strftime("%Y-%m"), r["currency"])
                ].append(r)
    for table, r in ((name, row) for name, population in populations.items() for row in population):
        rid = r["id"]
        if code in {"RC-001", "RC-002"}:
            field = "invoice_number" if table == "invoices" else "payment_reference"
            key = (
                r["vendor_id"],
                str(r.get(field, "")).strip().casefold(),
                r["currency"],
                decimal(r["gross_amount" if table == "invoices" else "amount"]),
            )
            duplicate_peers = duplicate_index[key]
            if len(duplicate_peers) > 1:
                emit(
                    r,
                    {
                        "matching_ids": sorted(duplicate_peers),
                        "amount": str(key[3]),
                        "currency": key[2],
                    },
                )
        elif code in {"RC-003", "RC-004", "RC-005", "RC-006"}:
            po = s.get("purchase_orders", r.get("purchase_order_id"))
            if code == "RC-003":
                if not po:
                    emit(r, {"reason": "No linked purchase order"})
                continue
            if not po:
                emit(r, {"reason": "Missing purchase order; see RC-003"}, True)
                continue
            if r["currency"] != po["currency"]:
                emit(r, {"reason": "No FX conversion snapshot"}, True)
                continue
            if code == "RC-004":
                expected = ZERO
                incomplete = not s.lines[rid]
                for line in s.lines[rid]:
                    ordered = s.get("purchase_order_items", line.get("purchase_order_item_id"))
                    if not ordered or ordered["purchase_order_id"] != po["id"]:
                        incomplete = True
                    else:
                        expected += decimal(line["quantity"]) * decimal(ordered["unit_price"])
                if incomplete:
                    emit(r, {"reason": "Unmatched or missing PO/invoice lines"}, True)
                    continue
                if abs(decimal(r["net_amount"]) - expected) > decimal(p["amount_tolerance"]):
                    emit(
                        r,
                        {
                            "invoice_net": str(r["net_amount"]),
                            "ordered_value_for_billed_quantity": str(expected),
                            "purchase_order_id": str(po["id"]),
                        },
                    )
            elif code == "RC-005":
                po_lines = s.po_lines[po["id"]]
                if not po_lines:
                    emit(r, {"reason": "Missing order lines"}, True)
                elif not any(s.received[line["id"]] > 0 for line in po_lines):
                    emit(r, {"purchase_order_id": str(po["id"]), "net_received": "0"})
            else:
                lines = s.lines[rid]
                if not lines:
                    emit(r, {"reason": "Missing invoice lines"}, True)
                    continue
                failures = []
                billed = sum(
                    (decimal(line["quantity"]) * decimal(line["unit_price"]) for line in lines),
                    ZERO,
                )
                if abs(decimal(r["net_amount"]) - billed) > decimal(p["amount_tolerance"]):
                    failures.append(
                        {
                            "reason": "Header does not reconcile to billed lines",
                            "header_net": str(r["net_amount"]),
                            "billed_net": str(billed),
                        }
                    )
                for line in lines:
                    ordered = s.get("purchase_order_items", line.get("purchase_order_item_id"))
                    if not ordered:
                        failures.append({"line_id": str(line["id"]), "reason": "Unmatched PO line"})
                        continue
                    qty = s.billed[ordered["id"]]
                    if (
                        ordered["purchase_order_id"] != po["id"]
                        or abs(decimal(line["unit_price"]) - decimal(ordered["unit_price"]))
                        > decimal(p["amount_tolerance"])
                        or qty - min(s.received[ordered["id"]], decimal(ordered["quantity"]))
                        > decimal(p["quantity_tolerance"])
                    ):
                        failures.append(
                            {
                                "line_id": str(line["id"]),
                                "billed_quantity": str(qty),
                                "received_quantity": str(s.received[ordered["id"]]),
                                "ordered_quantity": str(ordered["quantity"]),
                            }
                        )
                if failures:
                    emit(r, {"line_failures": failures})
        elif code in {"RC-007", "RC-008", "RC-009", "RC-019"}:
            before = stamp(r["executed_at"])
            approvals = s.approved("payment_id", rid, before)
            linked = [s.require("invoices", a["invoice_id"]) for a in s.allocations[rid]]
            if code == "RC-019":
                if not linked:
                    emit(r, {"reason": "Payment has no invoice allocation"}, True)
                elif any(not s.approved("invoice_id", i["id"], before) for i in linked):
                    emit(
                        r,
                        {
                            "invoice_ids": [str(i["id"]) for i in linked],
                            "executed_at": before.isoformat(),
                        },
                    )
                continue
            checks = [(r, approvals, "created_by_id", "amount")]
            checks += [
                (i, s.approved("invoice_id", i["id"], before), "submitted_by_id", "gross_amount")
                for i in linked
            ]
            failed, unknown = [], []
            for target, decisions, actor_field, amount_field in checks:
                if not decisions:
                    if code == "RC-007" and actor_field == "submitted_by_id":
                        # RC-019 owns missing invoice authorization at settlement.
                        # Still test every signed approval and the payment release itself.
                        continue
                    if code == "RC-007":
                        failed.append(
                            {
                                "target_id": str(target["id"]),
                                "reason": "No approved authority before payment",
                            }
                        )
                    else:
                        unknown.append(str(target["id"]))
                    continue
                for a in decisions:
                    actor = s.get("employees", a.get("actor_id"))
                    if not actor:
                        unknown.append(str(a["id"]))
                    elif code == "RC-007":
                        event = s.access_at(actor["id"], stamp(a["decided_at"]))
                        if s.identity_events and event is None:
                            unknown.append(str(a["id"]))
                        elif not (event or actor)["is_active"]:
                            failed.append(
                                {
                                    "approval_id": str(a["id"]),
                                    "actor_id": str(actor["id"]),
                                    "reason": "Inactive at approval"
                                    if event
                                    else "Inactive snapshot approver",
                                }
                            )
                    elif code == "RC-008":
                        initiator = s.get("employees", target.get(actor_field))
                        if not initiator:
                            unknown.append(str(target["id"]))
                        elif actor["id"] == initiator["id"] or (
                            actor.get("user_id")
                            and actor.get("user_id") == initiator.get("user_id")
                        ):
                            failed.append(
                                {
                                    "approval_id": str(a["id"]),
                                    "reason": "Initiator approved own transaction",
                                }
                            )
                    elif code == "RC-009":
                        if (
                            a.get("authority_amount") is None
                            or a.get("currency") != target["currency"]
                        ):
                            unknown.append(str(a["id"]))
                        elif decimal(target[amount_field]) > decimal(a["authority_amount"]):
                            failed.append(
                                {
                                    "approval_id": str(a["id"]),
                                    "amount": str(target[amount_field]),
                                    "authority": str(a["authority_amount"]),
                                }
                            )
            if failed:
                emit(r, {"failures": failed})
            elif unknown:
                emit(r, {"reason": "Incomplete approval evidence", "ids": unknown}, True)
        elif code == "RC-010":
            if not ZERO < decimal(r["total_amount"]) < threshold:
                continue
            ordered_at = stamp(r["ordered_at"])
            split_peers = [
                o
                for o in split_groups[split_key(r)]
                if abs((stamp(o["ordered_at"]) - ordered_at).total_seconds())
                <= p["window_days"] * 86400
            ]
            total = sum((decimal(o["total_amount"]) for o in split_peers), ZERO)
            if len(split_peers) > 1 and total > threshold:
                emit(
                    r,
                    {
                        "order_ids": sorted(str(o["id"]) for o in split_peers),
                        "aggregate": str(total),
                    },
                )
        elif code == "RC-011":
            history = [
                h
                for h in s.status[r["vendor_id"]]
                if stamp(h["effective_at"]) <= stamp(r["executed_at"])
            ]
            if not history:
                emit(r, {"reason": "No historical vendor status"}, True)
            else:
                latest = max(stamp(h["effective_at"]) for h in history)
                states = {h["status"] for h in history if stamp(h["effective_at"]) == latest}
                if len(states) != 1:
                    emit(r, {"reason": "Conflicting vendor statuses at same effective time"}, True)
                elif states != {"active"}:
                    emit(r, {"vendor_id": str(r["vendor_id"]), "status": next(iter(states))})
        elif code in {"RC-012", "RC-013"}:
            banks = [
                b
                for b in s.tables.get("vendor_bank_account_history", [])
                if b["vendor_id"] == rid
                and stamp(b["valid_from"]) <= s.scope.as_of
                and (not b.get("valid_to") or stamp(b["valid_to"]) > s.scope.as_of)
            ]
            bank_peers: set[str] = set()
            missing_bank_data = False
            for b in banks:
                if code == "RC-012":
                    bank_peers |= {
                        str(other["vendor_id"])
                        for other in s.banks[b["account_token"]]
                        if other["vendor_id"] != rid
                        and stamp(other["valid_from"]) <= s.scope.as_of
                        and (not other.get("valid_to") or stamp(other["valid_to"]) > s.scope.as_of)
                    }
                else:
                    employees = s.tables.get("employees", [])
                    missing_bank_data = (
                        any(not e.get("bank_account_token") for e in employees) or not employees
                    )
                    bank_peers |= {
                        str(e["id"])
                        for e in employees
                        if e.get("bank_account_token") == b["account_token"]
                    }
            if bank_peers:
                emit(r, {"related_ids": sorted(bank_peers)})
            elif not banks or missing_bank_data:
                emit(r, {"reason": "Incomplete bank-token coverage"}, True)
        elif code == "RC-014":
            if stamp(r["executed_at"]).weekday() in p["weekend_days"]:
                emit(r, {"executed_at": stamp(r["executed_at"]).isoformat()})
        elif code == "RC-015":
            hour = stamp(r["executed_at"]).astimezone(ZoneInfo("UTC")).hour
            if not p["start_hour"] <= hour < p["end_hour"]:
                emit(r, {"executed_at": stamp(r["executed_at"]).isoformat(), "timezone": "UTC"})
        elif code == "RC-016":
            missing = [key for key in p["required_fields"] if not str(r.get(key) or "").strip()]
            if missing:
                emit(r, {"missing_fields": missing})
        elif code == "RC-017":
            bank = s.get("vendor_bank_account_history", r.get("bank_account_history_id"))
            if not bank:
                emit(r, {"reason": "No referenced bank history"}, True)
            elif (
                bank["vendor_id"] != r["vendor_id"]
                or bank["account_token"] != r["account_token"]
                or stamp(bank["valid_from"]) > stamp(r["executed_at"])
                or (bank.get("valid_to") and stamp(bank["valid_to"]) <= stamp(r["executed_at"]))
                or not bank.get("approved_at")
                or stamp(bank["approved_at"]) > stamp(r["executed_at"])
                or not bank.get("approved_by_id")
                or bank["approved_by_id"] == bank.get("changed_by_id")
            ):
                emit(
                    r,
                    {
                        "bank_history_id": str(bank["id"]),
                        "reason": "Invalid or independently unapproved bank instruction",
                    },
                )
        elif code == "RC-018":
            if r["status"] not in {"submitted", "approved", "paid"}:
                continue
            peers = expense_groups[
                (r["employee_id"], day(r["expense_date"]).strftime("%Y-%m"), r["currency"])
            ]
            total = sum((decimal(c["amount"]) for c in peers), ZERO)
            if total > decimal(p["monthly_limit"]):
                emit(
                    r,
                    {"claim_ids": sorted(str(c["id"]) for c in peers), "monthly_total": str(total)},
                )
        elif code == "RC-020":
            actor_field = {
                "payments": "created_by_id",
                "invoices": "submitted_by_id",
                "purchase_orders": "requester_id",
                "expense_claims": "employee_id",
            }[table]
            employee = s.get("employees", r.get(actor_field))
            if s.identity_events:
                when = {
                    "payments": "executed_at",
                    "invoices": "invoice_date",
                    "purchase_orders": "ordered_at",
                    "expense_claims": "submitted_at",
                }[table]
                raw_time = r.get(when)
                if not employee or raw_time is None:
                    emit(r, {"reason": "Missing actor or event time"}, True)
                    continue
                instant = (
                    datetime.combine(day(raw_time), datetime.min.time(), tzinfo=UTC)
                    if table == "invoices"
                    else stamp(raw_time)
                )
                event = s.access_at(employee["id"], instant)
                if not event or instant > s.scope.as_of:
                    emit(r, {"reason": "No historical identity coverage"}, True)
                elif not event["is_active"]:
                    emit(
                        r,
                        {
                            "identity_event_id": str(event["id"]),
                            "actor_id": str(employee["id"]),
                            "reason": "Inactive source identity at transaction",
                        },
                    )
                continue
            user = s.get("users", employee.get("user_id")) if employee else None
            if not user:
                emit(r, {"reason": "No linked application user snapshot"}, True)
            elif not user["is_active"]:
                emit(
                    r,
                    {
                        "user_id": str(user["id"]),
                        "reason": "Inactive user snapshot; verify historical access",
                    },
                )
    result.duration_seconds = perf_counter() - started
    return result


def execute(
    snapshot: Snapshot,
    codes: list[str] | None = None,
    overrides: dict[str, dict[str, Any]] | None = None,
) -> list[Result]:
    codes = list(REGISTRY) if codes is None else codes
    if not codes or len(codes) != len(set(codes)) or set(codes) - REGISTRY.keys():
        raise ValueError("Select unique registered controls")
    if set(overrides or {}) - set(codes):
        raise ValueError("Parameters supplied for unselected control")
    return [run(snapshot, code, (overrides or {}).get(code, {})) for code in codes]


def exposure(snapshot: Snapshot, results: list[Result]) -> dict[str, Any]:
    """Obligation basis: count invoice gross once, never also its PO/payment/allocation."""
    obligations: dict[tuple[str, str, str], Decimal] = {}
    unknown = 0
    eligible = snapshot.eligible("invoices")
    eligible_ids = {i["id"] for i in eligible}
    targets = {item["target_table"] for result in results for item in result.exceptions}
    po_invoices = group(eligible if "purchase_orders" in targets else [], "purchase_order_id")
    vendor_invoices = group(eligible if "vendors" in targets else [], "vendor_id")
    for result in results:
        for item in result.exceptions:
            table, rid = item["target_table"], item["target_id"]
            row = snapshot.require(table, rid)
            invoices: list[dict[str, Any]] = []
            if table == "invoices":
                invoices = [row]
            elif table == "payments":
                invoices = [
                    snapshot.require("invoices", a["invoice_id"]) for a in snapshot.allocations[rid]
                ]
            elif table == "purchase_orders":
                invoices = po_invoices[rid]
            elif table == "vendors":
                invoices = vendor_invoices[rid]
            invoices = [i for i in invoices if i["id"] in eligible_ids]
            if invoices:
                for invoice in invoices:
                    obligations[("invoice", str(invoice["id"]), invoice["currency"])] = max(
                        ZERO, decimal(invoice["gross_amount"])
                    )
            elif table == "expense_claims":
                obligations[("expense", rid, row["currency"])] = max(ZERO, decimal(row["amount"]))
            else:
                unknown += 1
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for (_, _, currency), amount in obligations.items():
        totals[currency] += amount
    return {
        "basis": "unique gross obligations at risk, not estimated loss or cash recoverable",
        "by_currency": {c: str(v) for c, v in sorted(totals.items())},
        "unique_obligations": len(obligations),
        "unquantified_exceptions": unknown,
    }
