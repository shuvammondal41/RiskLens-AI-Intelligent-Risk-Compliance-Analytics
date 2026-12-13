"""As-of register analytics over bounded event/assessment snapshots; no currency aggregation."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any


def portfolio(
    events: list[dict[str, Any]], assessments: list[dict[str, Any]], as_of: datetime
) -> list[dict[str, Any]]:
    if as_of.tzinfo is None:
        raise ValueError("Explicit timezone required")
    states: dict[str, dict[str, Any]] = {}
    for event in sorted(events, key=lambda r: (r["at"], r["version"])):
        if event["at"] <= as_of:
            states[event["risk_id"]] = event["state"]
    latest: dict[str, dict[str, Any]] = {}
    for row in sorted(assessments, key=lambda r: (r["at"], r["id"])):
        if row["at"] <= as_of:
            latest[row["risk_id"]] = row
    output = []
    for rid, state in sorted(states.items()):
        if state["status"] == "closed":
            continue
        latest_assessment = latest.get(rid)
        output.append(
            {
                "risk_id": rid,
                "state": state,
                "assessment": latest_assessment,
                "current": bool(
                    latest_assessment
                    and latest_assessment["score"]
                    and not state["assessment_stale"]
                ),
            }
        )
    return output


def heatmap(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cells = {
        (likelihood, i): {"likelihood": likelihood, "impact": i, "count": 0, "above_appetite": 0}
        for likelihood in range(1, 6)
        for i in range(1, 6)
    }
    unscored = 0
    for row in rows:
        if not row["current"]:
            unscored += 1
            continue
        score = row["assessment"]["score"]
        cell = cells[score["likelihood"], score["impact"]]
        cell["count"] += 1
        cell["above_appetite"] += int(not score["within_appetite"])
    return {
        "basis": "inherent_likelihood_and_max_impact",
        "cells": list(cells.values()),
        "unscored_or_stale": unscored,
        "open_risks": len(rows),
    }


def trends(
    events: list[dict[str, Any]], assessments: list[dict[str, Any]], start: datetime, end: datetime
) -> list[dict[str, Any]]:
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Explicit timezone required")
    start, end = start.astimezone(UTC), end.astimezone(UTC)
    if start > end or (end.year - start.year) * 12 + end.month - start.month > 35:
        raise ValueError("Timezone-aware ordered range of at most 36 calendar months required")
    output = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        next_month = datetime(year + (month == 12), month % 12 + 1, 1, tzinfo=UTC)
        cutoff = min(end, next_month - timedelta(microseconds=1))
        rows = portfolio(events, assessments, cutoff)
        current = [row["assessment"]["score"] for row in rows if row["current"]]
        configurations = {json.dumps(row["policy"], sort_keys=True) for row in current}
        avg = (
            sum((Decimal(r["residual"]) for r in current), Decimal(0)) / len(current)
            if current and len(configurations) == 1
            else None
        )
        output.append(
            {
                "month": f"{year}-{month:02d}",
                "as_of": cutoff.isoformat(),
                "open_risks": len(rows),
                "scored": len(current),
                "unscored_or_stale": len(rows) - len(current),
                "above_appetite": sum(not r["within_appetite"] for r in current),
                "mixed_policy_configurations": len(configurations) > 1,
                "mean_residual": format(avg, ".4f") if avg is not None else None,
            }
        )
        year, month = next_month.year, next_month.month
    return output
