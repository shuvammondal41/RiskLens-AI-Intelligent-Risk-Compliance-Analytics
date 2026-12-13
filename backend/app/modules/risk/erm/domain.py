"""Pure, Decimal-based illustrative risk methodology and independent review guards."""

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

VERSION = "1.0.0"


def decimal(value: str | Decimal | int, maximum: str = "25") -> Decimal:
    if isinstance(value, (bool, float)):
        raise ValueError("Use a decimal string, never floating-point financial inputs")
    try:
        result = Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Invalid decimal") from exc
    if not result.is_finite() or not 0 <= result <= Decimal(maximum):
        raise ValueError("Decimal outside permitted range")
    if result != result.quantize(Decimal("0.0001")):
        raise ValueError("At most four decimal places")
    return result


def level(value: int) -> int:
    if type(value) is not int or value not in range(1, 6):
        raise ValueError("Likelihood/impact must be integers from 1 to 5")
    return value


@dataclass(frozen=True)
class Policy:
    likelihood: tuple[str, ...] = ("Rare", "Unlikely", "Possible", "Likely", "Almost certain")
    impact: tuple[str, ...] = ("Minor", "Limited", "Material", "Major", "Severe")
    thresholds: tuple[str, ...] = ("5", "10", "15")
    appetite: str = "6"
    categories: dict[str, str] = field(
        default_factory=lambda: {
            "financial": "Financial",
            "operational": "Operational",
            "compliance": "Compliance",
            "fraud": "Fraud risk",
            "cyber": "Cyber and data",
            "third_party": "Third party",
        }
    )
    category_appetites: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for scale in (self.likelihood, self.impact):
            if (
                not isinstance(scale, (tuple, list))
                or len(scale) != 5
                or any(not isinstance(s, str) or not s.strip() or len(s) > 500 for s in scale)
            ):
                raise ValueError("Exactly five nonblank scale descriptions required")
        if not isinstance(self.thresholds, (tuple, list)):
            raise ValueError("Severity boundaries must be a list")
        thresholds = tuple(decimal(v) for v in self.thresholds)
        if len(thresholds) != 3 or not 0 < thresholds[0] < thresholds[1] < thresholds[2] <= 25:
            raise ValueError("Three strictly increasing positive severity boundaries required")
        decimal(self.appetite)
        if (
            not isinstance(self.categories, dict)
            or not 1 <= len(self.categories) <= 32
            or any(
                not isinstance(k, str)
                or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", k)
                or not isinstance(v, str)
                or not v.strip()
                or len(v) > 160
                for k, v in self.categories.items()
            )
        ):
            raise ValueError("Invalid category catalog")
        if (
            not isinstance(self.category_appetites, dict)
            or not self.category_appetites.keys() <= self.categories.keys()
        ):
            raise ValueError("Unknown appetite category")
        for value in self.category_appetites.values():
            decimal(value)

    def document(self) -> dict[str, Any]:
        return {
            "likelihood": list(self.likelihood),
            "impact": list(self.impact),
            "thresholds": [format(decimal(v), ".4f") for v in self.thresholds],
            "appetite": format(decimal(self.appetite), ".4f"),
            "categories": dict(self.categories),
            "category_appetites": {
                k: format(decimal(v), ".4f") for k, v in self.category_appetites.items()
            },
        }

    def severity(self, value: Decimal) -> str:
        return ("low", "medium", "high", "critical")[
            sum(value >= decimal(t) for t in self.thresholds)
        ]


def score(
    policy: Policy,
    likelihood: int,
    financial_impact: int,
    operational_impact: int,
    effectiveness: str,
    category: str,
    appetite: str | None = None,
    exposure_amount: str | None = None,
    currency: str | None = None,
) -> dict[str, Any]:
    likelihood, financial_impact, operational_impact = map(
        level, (likelihood, financial_impact, operational_impact)
    )
    if category not in policy.categories:
        raise ValueError("Category is not present in the selected policy")
    effectiveness_value = decimal(effectiveness, "1")
    impact = max(financial_impact, operational_impact)
    inherent = Decimal(likelihood * impact)
    residual = inherent * (1 - effectiveness_value)
    appetite_value = decimal(
        appetite
        if appetite is not None
        else policy.category_appetites.get(category, policy.appetite)
    )
    if (exposure_amount is None) != (currency is None):
        raise ValueError("Financial estimate and currency must be supplied together")
    if currency is not None and not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Three uppercase currency letters required; no FX conversion")
    exposure = (
        decimal(exposure_amount, "9999999999999999.9999") if exposure_amount is not None else None
    )
    return {
        "method_version": VERSION,
        "likelihood": likelihood,
        "financial_impact": financial_impact,
        "operational_impact": operational_impact,
        "impact": impact,
        "effectiveness": format(effectiveness_value, ".4f"),
        "inherent": format(inherent, ".4f"),
        "residual": format(residual, ".4f"),
        "inherent_severity": policy.severity(inherent),
        "residual_severity": policy.severity(residual),
        "appetite": format(appetite_value, ".4f"),
        "within_appetite": residual <= appetite_value,
        "exposure_amount": format(exposure, ".4f") if exposure is not None else None,
        "currency": currency,
        "policy": policy.document(),
    }


def writer(role: str, actor_id: str, owner_id: str | None = None) -> None:
    if role not in {"admin", "analyst"} or (
        role == "analyst" and owner_id is not None and actor_id != owner_id
    ):
        raise PermissionError("Assigned risk owner or admin required")


@dataclass(frozen=True)
class Context:
    status: str
    actor_id: str
    role: str
    owner_id: str
    creator_id: str | None
    assessor_id: str | None = None
    assessed: bool = False
    stale: bool = True
    reviewed: bool = False
    within_appetite: bool = False
    evidence_count: int = 0
    mitigation: str = ""
    review_date: date | None = None


def transition(context: Context, action: str, today: date) -> tuple[str, bool | None]:
    if context.status not in {"open", "mitigating", "accepted", "closed"}:
        raise ValueError("Unknown risk status")
    if action in {"review", "accept", "close"}:
        if context.role != "auditor" or context.actor_id in {
            context.owner_id,
            context.creator_id,
            context.assessor_id,
        }:
            raise PermissionError("Independent auditor required")
        if (
            context.status == "closed"
            or not context.assessed
            or context.stale
            or not context.evidence_count
        ):
            raise ValueError("Current assessment and supporting evidence required")
        if context.review_date is None or context.review_date < today:
            raise ValueError("Review date is overdue or missing")
        if action != "review" and (not context.reviewed or not context.within_appetite):
            raise ValueError("Reviewed residual risk within appetite required; escalate otherwise")
        if action == "close" and context.status not in {"mitigating", "accepted"}:
            raise ValueError("Only mitigated/accepted risks may close")
        return {"review": context.status, "accept": "accepted", "close": "closed"}[
            action
        ], False if action != "review" else None
    writer(context.role, context.actor_id, context.owner_id)
    if action == "reopen":
        if context.status != "closed":
            raise ValueError("Only closed risks may reopen")
        return "open", None
    if context.status == "closed":
        raise ValueError("Reopen before changing a closed risk")
    if action in {"edit", "assess", "link_control", "link_evidence"}:
        return "open", None
    if action == "escalate":
        return "open", True
    if action == "mitigate":
        if not context.mitigation.strip():
            raise ValueError("Mitigation strategy required")
        return "mitigating", None
    raise ValueError("Unsupported risk action")


def evidence_target(kind: str, present: set[str]) -> None:
    expected = {
        "note": set(),
        "control": {"violation_id"},
        "audit": {"evidence_id"},
        "anomaly": {"anomaly_run_id", "invoice_id"},
    }
    if kind not in expected or present != expected[kind]:
        raise ValueError("Evidence target does not match kind")


def anomaly_evidence(
    run: dict[str, Any], dataset_id: str, department_id: str, invoice_id: str
) -> dict[str, Any]:
    if (
        run["dataset_id"] != dataset_id
        or run["department_id"] != department_id
        or run["status"] != "succeeded"
    ):
        raise PermissionError("Department anomaly run not accessible")
    result = run["result"]
    ids = result.get("invoice_ids", [])
    if invoice_id not in ids or not result["flagged"][ids.index(invoice_id)]:
        raise ValueError("Only a flagged invoice in this run may be linked")
    return {
        "run_id": run["id"],
        "invoice_id": invoice_id,
        "score": result["scores"][ids.index(invoice_id)],
        "model_version_id": run["model_version_id"],
        "notice": "Unconfirmed anomaly recommendation",
    }
