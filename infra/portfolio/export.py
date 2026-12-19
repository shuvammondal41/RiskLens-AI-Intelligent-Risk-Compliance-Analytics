"""From the repository root with PYTHONPATH=backend, pass the release-source path."""

import csv
import hashlib
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

from app.modules.risk.controls.registry import REGISTRY


def require(valid):
    if not valid:
        raise ValueError("Source does not reconcile to the synthetic release")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def units(value):
    result = Decimal(value) * 10000
    require(result == int(result) and 0 <= result < 2**53)
    return int(result)


def ledger(source, scale, evidence):
    meta = json.loads((source / "metadata.json").read_text())
    require(meta["synthetic"] is True and meta["dataset_id"] == scale["dataset"])
    files = sorted((source / "operational").glob("*.csv"))
    hashes = {}
    raw = hashlib.sha256()
    for file in files:
        content = file.read_bytes()
        hashes[file.stem] = digest(content)
        raw.update(file.name.encode())
        raw.update(content)
    require(digest(json.dumps(hashes, sort_keys=True).encode()) == scale["checksum"])
    require(
        raw.hexdigest()
        == evidence["controls"]["operational_sha256"]
        == evidence["ml"]["source_checksum"]
    )

    def rows(name):
        with (source / "operational" / (name + ".csv")).open(newline="") as handle:
            yield from csv.DictReader(handle)

    def aliases(name):
        return {r["id"]: i for i, r in enumerate(rows(name), 1)}

    departments, vendors = aliases("departments"), aliases("vendors")
    orders = {
        r["id"]: units(r["total_amount"]) for r in rows("purchase_orders") if r["currency"] == "USD"
    }
    cells = {}
    sample = {}
    seen = set()
    for row in rows("invoices"):
        if row["status"] != "posted":
            continue
        require(row["currency"] == "USD" and row["id"] not in seen)
        seen.add(row["id"])
        day = date.fromisoformat(row["invoice_date"])
        require(day.year == 2025)
        dept = departments[row["department_id"]]
        key = dept, day.month
        agg = cells.setdefault(key, dict(dept=dept, month=day.month, count=0, gross=0, missing=0))
        order = row["purchase_order_id"]
        require(not order or order in orders)
        amount = units(row["gross_amount"])
        agg["count"] += 1
        agg["gross"] += amount
        agg["missing"] += int(not order)
        # First record per department, month and order-link state. No free text or source IDs.
        group = key, bool(order)
        if group not in sample:
            sample[group] = dict(
                ref=f"INV-{len(sample) + 1:04}",
                dept=dept,
                month=day.month,
                day=day.isoformat(),
                vendor=vendors[row["vendor_id"]],
                gross=amount,
                order=orders.get(order),
                allocations=[],
                approvals=[],
                receipts=[],
            )
            sample[group]["link"] = row["id"]
            sample[group]["po"] = order

    require(len(seen) == scale["posted"] and len(cells) == 120)
    require(sum(c["gross"] for c in cells.values()) == units(scale["usd"]))
    require(
        sum(c["missing"] for c in cells.values())
        == scale["all_controls"]["rules"]["RC-003"]["detected"]
    )
    by_invoice = {s.pop("link"): s for s in sample.values()}
    by_order = {}
    for record in sample.values():
        if po := record.pop("po"):
            by_order.setdefault(po, []).append(record)
    for row in rows("goods_receipts"):
        for record in by_order.get(row["purchase_order_id"], []):
            record["receipts"].append(date.fromisoformat(row["received_at"][:10]).isoformat())
    for row in rows("approval_records"):
        if row["invoice_id"] in by_invoice:
            require(row["decision"] in {"approved", "rejected", "pending"})
            by_invoice[row["invoice_id"]]["approvals"].append(row["decision"])
    for row in rows("payment_allocations"):
        if row["invoice_id"] in by_invoice:
            by_invoice[row["invoice_id"]]["allocations"].append(units(row["amount"]))
    return list(cells.values()), sorted(sample.values(), key=lambda s: s["day"], reverse=True)


def export(source):
    scale, evidence = (
        json.loads(Path(f"docs/release/{f}.json").read_text()) for f in ("scale", "evidence")
    )
    cells, sample = ledger(source, scale, evidence)
    controls = []
    for code, result in scale["all_controls"]["rules"].items():
        rule = REGISTRY[code]
        require(rule.version == scale["control_version"])
        controls.append(
            dict(
                code=code,
                name=rule.name,
                severity=rule.severity,
                action=rule.action,
                processed=result["processed"],
                exceptions=result["detected"],
                unknown=result["unknown"],
            )
        )
    indicators = [
        {k: row[k] for k in ("code", "name", "unit", "value", "evaluated")}
        for row in scale["indicators"]
    ]
    models = [
        dict(name=name, **{k: model["test"][k] for k in ("precision", "recall", "f1", "records")})
        for name, model in evidence["ml"]["models"].items()
    ]
    metrics = evidence["rag"]["final"]["metrics"]
    top = metrics["retrieval_at_k"]["6"]
    retrieval = dict(
        precision=top["macro_precision"],
        recall=top["macro_recall"],
        questions=top["eligible_cases"],
    )
    for k in (
        "citation_correctness",
        "citation_provenance_validity",
        "unsupported_evidence_abstention",
    ):
        retrieval[k] = f"{metrics[k]['numerator']}/{metrics[k]['denominator']}"
    pdf = Path("reports/generated/sample_executive_audit.pdf")
    require(
        digest(pdf.read_bytes())
        == "e73cb458719dff8e71fcba093e4b72a1b73ae7692f5f5d14b9e172737e340dc4"
    )
    page = " ".join(PdfReader(pdf).pages[0].extract_text().split())
    sections = {}
    for label, end in [
        ("Key findings", "Supporting evidence"),
        ("Root cause analysis", "Recommendations"),
        ("Management responses", "Remediation action plans"),
        ("Remediation action plans", "Page 1 of 2"),
    ]:
        sections[label] = page.split(label + " ")[1].split(" " + end)[0]
    result = dict(
        cells=cells,
        invoices=sample,
        controls=controls,
        indicators=indicators,
        models=models,
        retrieval=retrieval,
        audit=sections,
    )
    Path("frontend/portfolio/snapshot.json").write_text(json.dumps(result, indent=2) + "\n")
    print(len(cells), "cells", len(sample), "sample invoices", len(controls), "controls")


if __name__ == "__main__":
    export(Path(sys.argv[1]))
