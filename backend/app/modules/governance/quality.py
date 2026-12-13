"""Versioned invoice checks; source strings and operational records are never changed."""

import hashlib
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from time import perf_counter
from typing import Any, Literal, TypedDict
from uuid import UUID


class RuleStatistics(TypedDict):
    dimension: str
    passed: int
    failed: int
    not_evaluated: int


class DimensionStatistics(TypedDict):
    passed: int
    evaluated: int
    score: str | None


VERSION = "1.0.0"
FIELDS = (
    "source_record_id",
    "invoice_number",
    "vendor_id",
    "purchase_order_id",
    "approval_id",
    "department_id",
    "invoice_date",
    "due_date",
    "currency",
    "net_amount",
    "tax_amount",
    "freight_amount",
    "gross_amount",
)
REQUIRED = tuple(f for f in FIELDS if f not in {"purchase_order_id", "approval_id"})
RULES = {
    "DQ-001": ("schema_conformity", "Exact invoice header schema"),
    "DQ-002": ("completeness", "Required fields populated"),
    "DQ-003": ("validity", "Canonical UUID references and bounded identifiers"),
    "DQ-004": ("validity", "Strict ISO calendar dates"),
    "DQ-005": ("validity", "Finite positive gross and nonnegative NUMERIC(20,4) components"),
    "DQ-006": ("validity", "Currency in configured approved codes"),
    "DQ-007": ("uniqueness", "Source identifier unique within upload"),
    "DQ-008": ("uniqueness", "Vendor invoice reference unique in upload and reference snapshot"),
    "DQ-009": ("referential_integrity", "Vendor exists in reference snapshot"),
    "DQ-010": ("referential_integrity", "Purchase order present and known"),
    "DQ-011": ("referential_integrity", "Known invoice approval with approved decision"),
    "DQ-012": ("consistency", "Invoice and PO currencies agree"),
    "DQ-013": ("referential_integrity", "PO vendor/department and approval target agree"),
    "DQ-014": ("accuracy", "Gross equals net plus tax plus freight within tolerance"),
    "DQ-015": ("timeliness", "Invoice date within configured age of explicit as-of date"),
    "DQ-016": ("referential_integrity", "Department exists"),
    "DQ-017": ("consistency", "Due date is on or after invoice date"),
    "DQ-018": ("validity", "Text identifiers contain no spreadsheet formula prefix"),
}
DIMENSIONS = tuple(sorted({v[0] for v in RULES.values()}))


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def money(value: str) -> Decimal:
    if not isinstance(value, str) or not re.fullmatch(
        r"-?(0|[1-9][0-9]{0,15})(\.[0-9]{1,4})?", value
    ):
        raise ValueError("Expected plain NUMERIC(20,4) decimal string")
    return Decimal(value)


def iso_date(value: str) -> date:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected ISO date")
    return date.fromisoformat(value)


def uuid_ok(value: str) -> bool:
    try:
        return str(UUID(value)) == value
    except (ValueError, AttributeError):
        return False


@dataclass(frozen=True)
class Policy:
    as_of: str
    enabled: tuple[str, ...] = tuple(RULES)
    currencies: tuple[str, ...] = ("USD", "EUR", "GBP", "INR")
    max_age_days: int = 366
    amount_tolerance: str = "0.0000"

    def __post_init__(self) -> None:
        iso_date(self.as_of)
        if (
            not self.enabled
            or len(set(self.enabled)) != len(self.enabled)
            or not set(self.enabled) <= RULES.keys()
        ):
            raise ValueError("Select unique known validation rules")
        if (
            not self.currencies
            or len(self.currencies) > 50
            or any(not re.fullmatch(r"[A-Z]{3}", c) for c in self.currencies)
        ):
            raise ValueError("Approved currency codes required")
        if type(self.max_age_days) is not int or not 0 <= self.max_age_days <= 36500:
            raise ValueError("Age limit must be 0 to 36500 days")
        if not Decimal(0) <= money(self.amount_tolerance) <= Decimal("100"):
            raise ValueError("Tolerance must be 0 to 100")
        object.__setattr__(self, "enabled", tuple(sorted(self.enabled)))
        object.__setattr__(self, "currencies", tuple(sorted(set(self.currencies))))
        object.__setattr__(self, "amount_tolerance", format(money(self.amount_tolerance), ".4f"))


def authorize_upload(role: str) -> None:
    if role not in {"admin", "analyst"}:
        raise PermissionError("Upload and validation require admin or analyst")


def authorize_review(role: str, reviewer: str, uploader: str, requester: str) -> None:
    if role != "auditor" or reviewer in {uploader, requester}:
        raise PermissionError("Independent auditor required")


def check_upload_scope(rows: list[dict[str, str]], department_id: str | None) -> None:
    if department_id and any(r.get("department_id") != department_id for r in rows):
        raise PermissionError("Every uploaded row must match the actor department")


def validate(
    rows: list[dict[str, str]], headers: list[str], reference: dict[str, Any], policy: Policy
) -> dict[str, Any]:
    start = perf_counter()
    source_ids = Counter(r.get("source_record_id", "") for r in rows)
    invoice_keys = Counter(
        (r.get("vendor_id", ""), r.get("invoice_number", "").strip().casefold()) for r in rows
    )
    existing: dict[tuple[str, str], set[str]] = {}
    for vendor, number, source_id in reference["invoice_keys"]:
        existing.setdefault((vendor, number), set()).add(source_id)
    stats: dict[str, RuleStatistics] = {
        code: {"dimension": RULES[code][0], "passed": 0, "failed": 0, "not_evaluated": 0}
        for code in policy.enabled
    }
    exceptions = []
    rejected = 0
    for number, row in enumerate(rows, start=2):

        def present(*fields: str, source: dict[str, str] = row) -> bool:
            return all(bool(source.get(f, "").strip()) for f in fields)

        outcomes: dict[str, bool | None] = {}
        outcomes["DQ-001"] = set(headers) == set(FIELDS)
        outcomes["DQ-002"] = present(*REQUIRED)
        outcomes["DQ-003"] = (
            all(uuid_ok(row.get(f, "")) for f in ("vendor_id", "department_id"))
            and all(not row.get(f) or uuid_ok(row[f]) for f in ("purchase_order_id", "approval_id"))
            and all(
                0 < len(row.get(f, "")) <= limit
                for f, limit in (("source_record_id", 160), ("invoice_number", 120))
            )
        )
        dates: dict[str, date] = {}
        amounts: dict[str, Decimal] = {}
        for field in ("invoice_date", "due_date"):
            try:
                dates[field] = iso_date(row.get(field, ""))
            except ValueError:
                pass
        outcomes["DQ-004"] = len(dates) == 2
        for field in ("net_amount", "tax_amount", "freight_amount", "gross_amount"):
            try:
                amounts[field] = money(row.get(field, ""))
            except (ValueError, InvalidOperation):
                pass
        outcomes["DQ-005"] = (
            len(amounts) == 4
            and all(v >= 0 for v in amounts.values())
            and amounts.get("gross_amount", Decimal(0)) > 0
        )
        outcomes["DQ-006"] = row.get("currency") in policy.currencies
        outcomes["DQ-007"] = (
            source_ids[row.get("source_record_id", "")] == 1
            if present("source_record_id")
            else None
        )
        key = (row.get("vendor_id", ""), row.get("invoice_number", "").strip().casefold())
        outcomes["DQ-008"] = (
            invoice_keys[key] == 1
            and not (existing.get(key, set()) - {row.get("source_record_id", "")})
            if present("vendor_id", "invoice_number")
            else None
        )
        vendor = reference["vendors"].get(row.get("vendor_id", ""))
        po = reference["purchase_orders"].get(row.get("purchase_order_id", ""))
        approval = reference["approvals"].get(row.get("approval_id", ""))
        outcomes["DQ-009"] = vendor is not None if present("vendor_id") else None
        outcomes["DQ-010"] = po is not None
        outcomes["DQ-011"] = approval is not None and approval["decision"] == "approved"
        outcomes["DQ-012"] = row.get("currency") == po["currency"] if po else None
        target = reference["invoices"].get(approval["invoice_id"]) if approval else None
        outcomes["DQ-013"] = (
            (
                po["vendor_id"] == row.get("vendor_id")
                and po["department_id"] == row.get("department_id")
                and target is not None
                and target["vendor_id"] == row.get("vendor_id")
                and target["invoice_number"].strip().casefold()
                == row.get("invoice_number", "").strip().casefold()
                and target["department_id"] == row.get("department_id")
            )
            if po and approval
            else None
        )
        outcomes["DQ-014"] = (
            abs(
                amounts["gross_amount"]
                - amounts["net_amount"]
                - amounts["tax_amount"]
                - amounts["freight_amount"]
            )
            <= money(policy.amount_tolerance)
            if len(amounts) == 4
            else None
        )
        outcomes["DQ-015"] = (
            0 <= (iso_date(policy.as_of) - dates["invoice_date"]).days <= policy.max_age_days
            if "invoice_date" in dates
            else None
        )
        outcomes["DQ-016"] = (
            row.get("department_id") in reference["departments"]
            if present("department_id")
            else None
        )
        outcomes["DQ-017"] = dates["due_date"] >= dates["invoice_date"] if len(dates) == 2 else None
        outcomes["DQ-018"] = not any(
            row.get(f, "").lstrip().startswith(("=", "+", "-", "@"))
            for f in ("source_record_id", "invoice_number")
        )
        failures, unavailable = [], []
        for code in policy.enabled:
            outcome = outcomes[code]
            counter: Literal["not_evaluated", "passed", "failed"] = (
                "not_evaluated" if outcome is None else "passed" if outcome else "failed"
            )
            stats[code][counter] += 1
            if outcome is False:
                failures.append(code)
            if outcome is None:
                unavailable.append(code)
        if failures:
            rejected += 1
        if failures or unavailable:
            exceptions.append(
                {"row_number": number, "failed_rules": failures, "not_evaluated_rules": unavailable}
            )
    dimensions: dict[str, DimensionStatistics] = {}
    for dimension in DIMENSIONS:
        checks = [s for s in stats.values() if s["dimension"] == dimension]
        passed = sum(s["passed"] for s in checks)
        evaluated = passed + sum(s["failed"] for s in checks)
        dimensions[dimension] = {
            "passed": passed,
            "evaluated": evaluated,
            "score": str((Decimal(passed) * 100 / evaluated).quantize(Decimal("0.01")))
            if evaluated
            else None,
        }
    available = [Decimal(d["score"]) for d in dimensions.values() if d["score"] is not None]
    evaluated = sum(s["passed"] + s["failed"] for s in stats.values())
    possible = len(rows) * len(policy.enabled)
    return {
        "version": VERSION,
        "policy": asdict(policy),
        "records_validated": len(rows),
        "rejected_records": rejected,
        "rows_without_failures": len(rows) - rejected,
        "errors_detected": sum(s["failed"] for s in stats.values()),
        "rules": stats,
        "dimensions": dimensions,
        "score": str((sum(available, Decimal(0)) / len(available)).quantize(Decimal("0.01")))
        if available
        else None,
        "coverage_percent": str((Decimal(evaluated) * 100 / possible).quantize(Decimal("0.01")))
        if possible
        else None,
        "exceptions": exceptions,
        "duration_seconds": perf_counter() - start,
        "reference_hash": digest(reference),
    }
