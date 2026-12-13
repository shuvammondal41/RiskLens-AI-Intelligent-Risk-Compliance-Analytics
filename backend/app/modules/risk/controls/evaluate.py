"""Offline recipe-reference evaluation. Labels never enter the detection interface."""

import argparse
import csv
import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

from .engine import Result, Scope, Snapshot, execute, exposure
from .registry import REGISTRY

MAPPING = {
    "RC-001": {"duplicate_invoices"},
    "RC-002": {"duplicate_payments"},
    "RC-003": {"missing_purchase_orders"},
    "RC-004": {"invoice_amount_mismatches"},
    "RC-005": {"missing_goods_receipts"},
    "RC-006": {"missing_goods_receipts", "invoice_amount_mismatches"},
    "RC-007": {"unauthorized_approvals"},
    "RC-008": {"segregation_of_duties"},
    "RC-009": {"approval_threshold_violations"},
    "RC-010": {"split_purchases"},
    "RC-011": {"inactive_vendors"},
    "RC-012": {"shared_bank_accounts"},
    "RC-014": {"weekend_payments"},
    "RC-015": {"after_hours_payments"},
    "RC-017": {"unapproved_bank_changes"},
    "RC-019": {"payments_before_approval"},
}


def evaluate(
    snapshot: Snapshot, results: list[Result], labels: list[dict[str, Any]]
) -> dict[str, Any]:
    """Invoice-level projection; extra detections are provisional FPs, not adjudicated errors."""
    by_po: dict[str, set[str]] = {}
    by_vendor: dict[str, set[str]] = {}
    by_payment: dict[str, set[str]] = {}
    universe = {str(i["id"]) for i in snapshot.eligible("invoices")}
    for i in snapshot.eligible("invoices"):
        by_po.setdefault(str(i.get("purchase_order_id")), set()).add(str(i["id"]))
        by_vendor.setdefault(str(i["vendor_id"]), set()).add(str(i["id"]))
    for a in snapshot.tables.get("payment_allocations", []):
        by_payment.setdefault(str(a["payment_id"]), set()).add(str(a["invoice_id"]))
    metrics = {}
    for result in results:
        predictions: set[str] = set()
        for exception in result.exceptions:
            table, rid = exception["target_table"], exception["target_id"]
            predictions |= (
                {rid}
                if table == "invoices"
                else {"payments": by_payment, "purchase_orders": by_po, "vendors": by_vendor}.get(
                    table, {}
                ).get(rid, set())
            )
        predictions &= universe
        truth = {
            str(label["entity_id"])
            for label in labels
            if label["entity_table"] == "invoices"
            and label["scenario"] in MAPPING.get(result.code, set())
        } & universe
        supported = result.code in MAPPING and bool(truth)
        tp, fp, fn = len(predictions & truth), len(predictions - truth), len(truth - predictions)
        metrics[result.code] = {
            "reference_status": "recipe_reference_only"
            if supported
            else "not_evaluated_no_positive_recipe_reference",
            "records_processed": result.records_processed,
            "exceptions": len(result.exceptions),
            "not_evaluated": len(result.not_evaluated),
            "duration_seconds": result.duration_seconds,
            "reference_positives": len(truth) if supported else None,
            "true_positives": tp if supported else None,
            "false_positives": fp if supported else None,
            "false_negatives": fn if supported else None,
            "precision": tp / (tp + fp) if supported and tp + fp else None,
            "recall": tp / (tp + fn) if supported and tp + fn else None,
        }
    return metrics


def read_artifact(root: Path) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any], str]:
    meta = json.loads((root / "metadata.json").read_text())
    if (root / ".incomplete").exists() or not meta.get(
        "synthetic", meta.get("synthetic_only", False)
    ):
        raise ValueError("A complete synthetic artifact is required")
    tables = {}
    checksum = hashlib.sha256()
    for path in sorted((root / "operational").glob("*.csv")):
        contents = path.read_bytes()
        expected = meta["export"]["file_sha256"].get(path.stem)
        if hashlib.sha256(contents).hexdigest() != expected:
            raise ValueError(f"Source checksum mismatch: {path.stem}")
        checksum.update(path.name.encode())
        checksum.update(contents)
        with path.open(newline="") as handle:
            rows = []
            for raw in csv.DictReader(handle):
                row = {key: value if value != "" else None for key, value in raw.items()}
                for key, value in row.items():
                    if value is not None and (
                        key.endswith("_at") or key in {"valid_from", "valid_to"}
                    ):
                        row[key] = datetime.fromisoformat(value)
                    elif value is not None and key in {"invoice_date", "due_date", "expense_date"}:
                        row[key] = date.fromisoformat(value)
                    elif value is not None and key == "is_active":
                        row[key] = value.lower() == "true"
                rows.append(row)
            tables[path.stem] = rows
    if set(tables) != set(meta["export"]["file_sha256"]):
        raise ValueError("Missing operational tables")
    return tables, meta, checksum.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = perf_counter()
    tables, meta, source_checksum = read_artifact(args.artifact)
    dates = [i["invoice_date"] for i in tables["invoices"]]
    start, end = min(dates), max(dates)
    # Cover the retained reporting window, including payments after the last invoice date.
    conf = meta.get("configuration", meta.get("config", {}))
    start = date.fromisoformat(conf.get("start", start.isoformat()))
    end = date.fromisoformat(conf.get("end", end.isoformat()))
    scope = Scope(start, end, datetime.fromisoformat(f"{end}T23:59:59.999999+00:00"))
    snapshot = Snapshot(tables, scope)
    detection_started = perf_counter()
    results = execute(snapshot)
    detection_duration = perf_counter() - detection_started
    # Deliberately open labels only after all detections are fixed.
    with (args.artifact / "ground_truth" / "labels.jsonl").open(newline="") as handle:
        payload = handle.read()
        if hashlib.sha256(payload.encode()).hexdigest() != meta["export"]["labels_sha256"]:
            raise ValueError("Label checksum mismatch")
        labels = [json.loads(line) for line in payload.splitlines() if line.strip()]
    report = {
        "synthetic_only": True,
        "source_artifact": str(args.artifact),
        "operational_sha256": source_checksum,
        "controls": len(REGISTRY),
        "implementation_sha256": {
            name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ("engine.py", "registry.py", "evaluate.py")
        },
        "invoice_records": len(tables["invoices"]),
        "scope": str(scope),
        "detection_seconds": detection_duration,
        "metrics": evaluate(snapshot, results, labels),
        "exposure": exposure(snapshot, results),
        "limitations": [
            "Recipe labels are not exhaustive policy judgments; FP counts are provisional",
            "RC-013/016/018/020 have no injection reference and are not scored",
            "Invoice projection collapses payments; this is not payment-level accuracy",
            "No detector thresholds or source records were adjusted to improve these measurements",
            "Employee bank and linked user fields are absent in this artifact",
        ],
        "total_seconds": perf_counter() - started,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(report, handle, indent=2)
    print(
        json.dumps(
            {
                key: report[key]
                for key in ("controls", "invoice_records", "detection_seconds", "total_seconds")
            }
        )
    )


if __name__ == "__main__":
    main()
