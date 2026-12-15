"""Pure versioned governance rules; original illustrative policy, not NIST certification."""

import hashlib
import json
import math
from datetime import date, timedelta
from typing import Any

STATES = ("experimental", "under_review", "approved", "deprecated", "retired")
TRANSITIONS = {
    ("experimental", "submit"): "under_review",
    ("under_review", "return"): "experimental",
    ("under_review", "approve"): "approved",
    ("approved", "deprecate"): "deprecated",
    ("approved", "review_due"): "under_review",
    ("deprecated", "resubmit"): "under_review",
    **{(state, "retire"): "retired" for state in STATES if state != "retired"},
}
CARD_FIELDS = (
    "intended_use",
    "business_context",
    "stakeholders",
    "potential_harms",
    "limitations",
    "human_oversight",
    "explainability",
    "data_quality",
    "mitigation_strategy",
    "training_date",
)
DEFAULT_POLICY: dict[str, Any] = {
    "version": 1,
    "minimum_precision": 0.1,
    "minimum_recall": 0.1,
    "maximum_false_positive_rate": 0.5,
    "minimum_evaluation_records": 30,
    "evaluation_max_age_days": 90,
    "review_days": 90,
    "maximum_psi": 0.25,
    "minimum_monitoring_records": 100,
}


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False
        ).encode()
    ).hexdigest()


def policy(values: dict[str, Any]) -> dict[str, Any]:
    result = DEFAULT_POLICY | values
    if (
        set(result) != set(DEFAULT_POLICY)
        or type(result["version"]) is not int
        or result["version"] != 1
    ):
        raise ValueError("Unknown approval policy")
    for key in ("minimum_precision", "minimum_recall", "maximum_false_positive_rate"):
        value = result[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("Probability limits must be finite in [0,1]")
    for key, low, high in (
        ("minimum_evaluation_records", 30, 1000000),
        ("evaluation_max_age_days", 1, 365),
        ("review_days", 1, 365),
        ("minimum_monitoring_records", 100, 5000),
    ):
        if type(result[key]) is not int or not low <= result[key] <= high:
            raise ValueError("Invalid policy interval/sample size")
    if type(result["maximum_psi"]) not in (int, float) or not 0 < result["maximum_psi"] <= 10:
        raise ValueError("Invalid PSI threshold")
    return result


def validate_card(card: dict[str, Any], today: date) -> None:
    if set(card) != set(CARD_FIELDS) or any(
        not isinstance(card[k], str) or not 1 <= len(card[k].strip()) <= 4000 for k in CARD_FIELDS
    ):
        raise ValueError("Complete original model card required")
    if date.fromisoformat(card["training_date"]) > today:
        raise ValueError("Training date cannot be in the future")


def transition(
    state: str, action: str, role: str, actor: str, contributors: set[str], rationale: str
) -> str:
    target = TRANSITIONS.get((state, action))
    if not target or not rationale.strip():
        raise ValueError("Invalid lifecycle transition or empty rationale")
    if action in {"submit", "resubmit"}:
        if role not in {"admin", "analyst"}:
            raise PermissionError("Model custodian required")
    elif role != "auditor" or actor in contributors:
        raise PermissionError("Independent auditor required")
    return target


def approval_checks(
    evaluation: dict[str, Any],
    drift: dict[str, Any],
    rule: dict[str, Any],
    evaluated_on: date,
    monitored_on: date,
    today: date,
    blockers: int,
) -> None:
    policy(rule)
    if blockers:
        raise ValueError("Unresolved high/critical AI risks or incidents")
    for when in (evaluated_on, monitored_on):
        if not today - timedelta(days=rule["evaluation_max_age_days"]) <= when <= today:
            raise ValueError("Current non-future evaluation and drift evidence required")
    if (
        type(evaluation.get("records")) is not int
        or evaluation["records"] < rule["minimum_evaluation_records"]
    ):
        raise ValueError("Insufficient evaluation sample")
    for key, limit, maximum in (
        ("precision", rule["minimum_precision"], False),
        ("recall", rule["minimum_recall"], False),
        ("false_positive_rate", rule["maximum_false_positive_rate"], True),
    ):
        value = evaluation.get(key)
        if (
            value is None
            or type(value) not in (int, float)
            or not math.isfinite(value)
            or not 0 <= value <= 1
        ):
            raise ValueError("Measured finite evaluation metrics required")
        if value > limit if maximum else value < limit:
            raise ValueError("Evaluation fails the illustrative approval policy")
    if drift.get("insufficient_data") is not False or drift.get("drift_detected") is not False:
        raise ValueError("Resolve or investigate feature drift before approval")
    if not drift.get("features") or any(
        v.get("psi") is None
        or not math.isfinite(v["psi"])
        or not 0 <= v["psi"] < rule["maximum_psi"]
        for v in drift["features"].values()
    ):
        raise ValueError("Complete passing distribution evidence required")


def authorize_inference(state: str, next_review: date | None, today: date, blockers: int) -> None:
    if state != "approved" or next_review is None or next_review <= today or blockers:
        raise PermissionError("Current approved governance review without blocking issues required")


def issue_transition(
    kind: str,
    current: str,
    action: str,
    role: str,
    actor: str,
    contributors: set[str],
    evidence: str,
) -> str:
    if current in {"resolved", "accepted"} or not evidence.strip():
        raise ValueError("Open issue and documented evidence required")
    if action == "mitigate" and current == "open":
        if role not in {"admin", "analyst"}:
            raise PermissionError("Risk custodian required")
        return "mitigating"
    if action not in {"resolve", "accept"} or (action == "accept" and kind != "risk"):
        raise ValueError("Invalid issue action")
    if role != "auditor" or actor in contributors:
        raise PermissionError("Independent issue reviewer required")
    return "resolved" if action == "resolve" else "accepted"
