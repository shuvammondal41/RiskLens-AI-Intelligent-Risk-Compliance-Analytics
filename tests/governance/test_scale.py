"""Opt-in bounded pipeline measurement, using original synthetic fixture references."""

import csv
import hashlib
import io
import json
import os
import platform
from pathlib import Path
from time import perf_counter
from uuid import NAMESPACE_URL, uuid5

import pytest

from app.modules.governance.parsing import parse
from app.modules.governance.quality import FIELDS, Policy, validate

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(
    os.getenv("RUN_QUALITY_SCALE") != "1", reason="Explicit scale measurement opt-in"
)
def test_ten_thousand_row_pipeline():
    started = perf_counter()
    with (ROOT / "data/samples/invoices.csv").open(newline="") as stream:
        clean = next(csv.DictReader(stream))
    refs = json.loads((ROOT / "data/samples/reference.json").read_text())
    refs["invoice_keys"], refs["invoices"], refs["approvals"] = [], {}, {}
    rows = []
    for index in range(10000):
        invoice_id = str(uuid5(NAMESPACE_URL, f"risklens-quality-invoice:{index}"))
        approval_id = str(uuid5(NAMESPACE_URL, f"risklens-quality-approval:{index}"))
        row = {
            **clean,
            "source_record_id": f"quality-{index}",
            "invoice_number": f"QUALITY-{index}",
            "approval_id": approval_id,
        }
        refs["invoice_keys"].append(
            [row["vendor_id"], row["invoice_number"].casefold(), row["source_record_id"]]
        )
        refs["invoices"][invoice_id] = {
            k: row[k] for k in ("vendor_id", "invoice_number", "department_id")
        }
        refs["approvals"][approval_id] = {"invoice_id": invoice_id, "decision": "approved"}
        # Fixed overlapping fault schedules; no parameter tuning or accuracy inference.
        if index % 101 == 0:
            row["gross_amount"] = "102.1237"
        if index % 137 == 0:
            row["vendor_id"] = invoice_id
        if index % 173 == 0:
            row["invoice_date"] = "2025-02-29"
        if index % 211 == 0:
            row["currency"] = "EUR"
        if index % 251 == 0:
            row["approval_id"] = ""
        if index and index % 307 == 0:
            row = rows[-1].copy()
        rows.append(row)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    raw = output.getvalue().encode()
    parsed = parse(raw, "scale.csv", "text/csv")
    report = validate(parsed.rows, parsed.headers, refs, Policy(as_of="2025-12-31"))
    assert report["records_validated"] == 10000
    assert report["rules"]["DQ-007"]["failed"] == 64
    assert report["errors_detected"] > report["rejected_records"] > 100
    report.update(
        {
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_bytes": len(raw),
            "end_to_end_seconds": perf_counter() - started,
            "python": platform.python_version(),
            "platform": platform.platform(),
            "context": "10000-row synthetic test fixture; no database writes or HTTP calls",
            "code_hashes": {
                str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [
                    Path(__file__),
                    ROOT / "backend/app/modules/governance/quality.py",
                    ROOT / "backend/app/modules/governance/parsing.py",
                ]
            },
        }
    )
    target = ROOT / os.getenv("QUALITY_REPORT", "reports/generated/quality-scale.json")
    with target.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
