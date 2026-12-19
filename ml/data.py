"""Labels are read only by offline training; identity/group values never become features."""

import hashlib
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from app.modules.risk.controls.evaluate import read_artifact


def load(root: Path) -> Any:
    tables, meta, checksum = read_artifact(root)
    path = root / "ground_truth" / "labels.jsonl"
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != meta["export"]["labels_sha256"]:
        raise ValueError("Ground truth checksum mismatch")
    labels = [json.loads(line) for line in content.splitlines() if line]
    return tables, meta, checksum, labels


def targets_and_groups(tables: Any, invoices: Any, labels: Any) -> Any:
    """Union related recipe labels onto invoice obligations; unlabeled is not proven normal."""
    ids = {str(r["id"]) for r in invoices}
    index = defaultdict(set)
    for row in invoices:
        iid = str(row["id"])
        for table, key in (
            ("invoices", "id"),
            ("vendors", "vendor_id"),
            ("purchase_orders", "purchase_order_id"),
        ):
            if row.get(key) is not None:
                index[table, str(row[key])].add(iid)
    for row in tables.get("payment_allocations", []):
        if str(row["invoice_id"]) in ids:
            index["payments", str(row["payment_id"])].add(str(row["invoice_id"]))
    for row in tables.get("approval_records", []):
        related = set()
        for table, key in (
            ("invoices", "invoice_id"),
            ("payments", "payment_id"),
            ("purchase_orders", "purchase_order_id"),
            ("vendors", "vendor_id"),
        ):
            if row.get(key) is not None:
                related |= index[table, str(row[key])]
        index["approval_records", str(row["id"])] |= related
    parent = {iid: iid for iid in ids}

    def find(iid: Any) -> Any:
        while parent[iid] != iid:
            parent[iid] = parent[parent[iid]]
            iid = parent[iid]
        return iid

    def join(members: Any) -> Any:
        members = sorted(members)
        if members:
            for iid in members[1:]:
                a, b = find(members[0]), find(iid)
                parent[max(a, b)] = min(a, b)

    duplicates = defaultdict(set)
    for row in invoices:
        duplicates[str(row["vendor_id"]), row["invoice_number"].strip().casefold()].add(
            str(row["id"])
        )
    for members in duplicates.values():
        join(members)
    positive: set[str] = set()
    recipes: defaultdict[str, set[str]] = defaultdict(set)
    unsupported = set()
    for label in labels:
        related = index[label["entity_table"], str(label["entity_id"])]
        positive |= related
        recipes[label["group_id"]] |= related
        if not related:
            unsupported.add(label["entity_table"])
    for members in recipes.values():
        join(members)
    return (
        np.array([int(str(r["id"]) in positive) for r in invoices]),
        [find(str(r["id"])) for r in invoices],
        sorted(unsupported),
    )


def split(invoices: Any, groups: Any, train_end: date, validation_end: date) -> Any:
    if train_end >= validation_end:
        raise ValueError("Chronological boundaries must increase")
    assigned = [
        0 if r["invoice_date"] <= train_end else 1 if r["invoice_date"] <= validation_end else 2
        for r in invoices
    ]
    first: dict[str, int] = {}
    for group, partition in zip(groups, assigned, strict=True):
        first[group] = min(partition, first.get(group, partition))
    masks = [
        np.array([p == part and first[g] == part for p, g in zip(assigned, groups, strict=True)])
        for part in range(3)
    ]
    if any(mask.sum() == 0 for mask in masks):
        raise ValueError("Every chronological split must contain records after group purging")
    return masks


def mature_splits(
    invoices: Any,
    masks: Any,
    train_end: Any,
    validation_end: Any,
    observation_end: Any,
    days: Any = 30,
    latest: Any = None,
) -> Any:
    """Simulated label-availability delay; embargo outcome windows before every boundary."""
    if days < 0 or days > 365:
        raise ValueError("Invalid outcome maturity horizon")
    # shortcut: labels lack review timestamps; use real availability times before live training.
    latest = latest or {}
    boundaries = (train_end, validation_end, observation_end)
    return [
        mask
        & np.array(
            [
                max(
                    r["invoice_date"] + timedelta(days=days),
                    latest.get(str(r["id"]), r["invoice_date"]),
                )
                <= boundary
                for r in invoices
            ]
        )
        for mask, boundary in zip(masks, boundaries, strict=True)
    ]
