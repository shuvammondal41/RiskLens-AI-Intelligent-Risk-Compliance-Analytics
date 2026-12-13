from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.modules.risk.erm.domain import Context, Policy, decimal, score, transition

TODAY = date(2026, 12, 13)


def calculate(**changes):
    arguments = {
        "likelihood": 5,
        "financial_impact": 5,
        "operational_impact": 2,
        "effectiveness": "0.8",
        "category": "financial",
    }
    arguments.update(changes)
    return score(Policy(), **arguments)


@pytest.mark.parametrize(
    "likelihood,impact", [(likelihood, i) for likelihood in range(1, 6) for i in range(1, 6)]
)
def test_all_heatmap_cells_and_effectiveness_endpoints(likelihood, impact):
    for effectiveness in ("0", "0.5", "1"):
        result = calculate(
            likelihood=likelihood,
            financial_impact=impact,
            operational_impact=1,
            effectiveness=effectiveness,
        )
        inherent = Decimal(likelihood * impact)
        assert Decimal(result["inherent"]) == inherent
        assert Decimal(result["residual"]) == inherent * (1 - Decimal(effectiveness))
        assert 0 <= Decimal(result["residual"]) <= inherent <= 25


def test_illustrative_example_and_conservative_maximum_impact():
    result = calculate()
    assert result["inherent"] == "25.0000" and result["residual"] == "5.0000"
    assert result["within_appetite"]
    assert calculate(financial_impact=1, operational_impact=4)["impact"] == 4
    assert calculate(effectiveness="0.3333")["residual"] == "16.6675"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("0", "low"),
        ("4.9999", "low"),
        ("5", "medium"),
        ("9.9999", "medium"),
        ("10", "high"),
        ("14.9999", "high"),
        ("15", "critical"),
        ("25", "critical"),
    ],
)
def test_severity_boundaries(value, expected):
    assert Policy().severity(Decimal(value)) == expected


def test_appetite_inclusive_and_category_or_risk_override():
    config = Policy(category_appetites={"financial": "4.9999"})
    args = dict(
        likelihood=5,
        financial_impact=5,
        operational_impact=1,
        effectiveness="0.8",
        category="financial",
    )
    assert not score(config, **args)["within_appetite"]
    assert score(config, appetite="5", **args)["within_appetite"]
    assert score(config, appetite="0", **(args | {"effectiveness": "1"}))["within_appetite"]


@pytest.mark.parametrize(
    "field,bad",
    [
        ("likelihood", 0),
        ("likelihood", 6),
        ("likelihood", True),
        ("likelihood", 1.5),
        ("financial_impact", "3"),
        ("operational_impact", -1),
        ("effectiveness", "1.0001"),
        ("effectiveness", "80"),
        ("effectiveness", "-0.1"),
        ("effectiveness", "NaN"),
        ("effectiveness", "Infinity"),
        ("effectiveness", "0.00001"),
        ("effectiveness", 0.8),
        ("effectiveness", True),
        ("category", "unknown"),
        ("appetite", "25.0001"),
    ],
)
def test_invalid_scoring_inputs(field, bad):
    with pytest.raises(ValueError):
        calculate(**{field: bad})


@pytest.mark.parametrize(
    "bad", ["-1", "NaN", "Infinity", "10000000000000000", "1.00001", 0.1, True, "not-money"]
)
def test_invalid_financial_estimates(bad):
    with pytest.raises(ValueError):
        calculate(exposure_amount=bad, currency="USD")


def test_money_preserved_as_decimal_strings_and_never_discounted_by_control_estimate():
    for amount in ("0", "0.0001", "1234567890123456.1234", "9999999999999999.9999"):
        result = calculate(exposure_amount=amount, currency="USD")
        assert Decimal(result["exposure_amount"]) == Decimal(amount)
    assert decimal("0.1") + decimal("0.2") == Decimal("0.3")
    with pytest.raises(ValueError):
        calculate(exposure_amount="1")
    with pytest.raises(ValueError):
        calculate(currency="USD")
    with pytest.raises(ValueError):
        calculate(exposure_amount="1", currency="usd")


@pytest.mark.parametrize(
    "config",
    [
        {"likelihood": ("one",)},
        {"impact": ("",) * 5},
        {"thresholds": ("10", "5", "15")},
        {"thresholds": ("5", "5", "15")},
        {"thresholds": ("0", "10", "15")},
        {"categories": {}},
        {"categories": {"Bad Code": "bad"}},
        {"category_appetites": {"missing": "3"}},
    ],
)
def test_invalid_policy(config):
    with pytest.raises(ValueError):
        Policy(**config)


def test_policy_roundtrip_and_custom_descriptions_thresholds():
    policy = Policy(
        likelihood=("A", "B", "C", "D", "E"), thresholds=("1", "2", "3"), appetite="2.5"
    )
    assert Policy(**policy.document()).document() == policy.document()
    assert policy.severity(Decimal(3)) == "critical"


def ctx(**changes):
    base = Context(
        status="open",
        actor_id="reviewer",
        role="auditor",
        owner_id="owner",
        creator_id="creator",
        assessor_id="assessor",
        assessed=True,
        stale=False,
        reviewed=True,
        within_appetite=True,
        evidence_count=1,
        mitigation="Implement dual review",
        review_date=TODAY,
    )
    return replace(base, **changes)


@pytest.mark.parametrize(
    "action,status,expected",
    [
        ("review", "open", "open"),
        ("accept", "open", "accepted"),
        ("close", "accepted", "closed"),
        ("close", "mitigating", "closed"),
    ],
)
def test_independent_review_acceptance_and_closure(action, status, expected):
    assert transition(ctx(status=status), action, TODAY)[0] == expected


@pytest.mark.parametrize("actor", ["owner", "creator", "assessor"])
def test_self_review_forbidden_even_after_role_change(actor):
    with pytest.raises(PermissionError):
        transition(ctx(actor_id=actor), "review", TODAY)


@pytest.mark.parametrize(
    "change",
    [
        {"stale": True},
        {"assessed": False},
        {"evidence_count": 0},
        {"review_date": date(2026, 12, 12)},
        {"review_date": None},
        {"status": "closed"},
    ],
)
def test_review_rejects_stale_missing_or_overdue_evidence(change):
    with pytest.raises(ValueError):
        transition(ctx(**change), "review", TODAY)


@pytest.mark.parametrize("action", ["accept", "close"])
def test_acceptance_closure_cannot_override_appetite_or_skip_review(action):
    for change in ({"within_appetite": False}, {"reviewed": False}):
        with pytest.raises(ValueError):
            transition(ctx(status="mitigating", **change), action, TODAY)


@pytest.mark.parametrize(
    "action", ["edit", "assess", "link_control", "link_evidence", "escalate", "mitigate"]
)
def test_owner_mutations_and_closed_risk_protection(action):
    owner = ctx(actor_id="owner", role="analyst")
    result = transition(owner, action, TODAY)
    assert result[0] == ("mitigating" if action == "mitigate" else "open")
    assert result[1] == (True if action == "escalate" else None)
    with pytest.raises(ValueError):
        transition(replace(owner, status="closed"), action, TODAY)


def test_reopen_and_transition_failures():
    owner = ctx(actor_id="owner", role="analyst", status="closed")
    assert transition(owner, "reopen", TODAY)[0] == "open"
    for role in ("viewer", "auditor", "unknown"):
        with pytest.raises(PermissionError):
            transition(replace(owner, role=role), "reopen", TODAY)
    with pytest.raises(PermissionError):
        transition(ctx(role="analyst", actor_id="other"), "edit", TODAY)
    with pytest.raises(ValueError):
        transition(ctx(role="analyst", actor_id="owner", mitigation=""), "mitigate", TODAY)
    with pytest.raises(ValueError):
        transition(ctx(), "close", TODAY)
    with pytest.raises(ValueError):
        transition(ctx(role="admin"), "reopen", TODAY)


@pytest.mark.parametrize(
    "kind,present",
    [
        ("note", set()),
        ("control", {"violation_id"}),
        ("audit", {"evidence_id"}),
        ("anomaly", {"anomaly_run_id", "invoice_id"}),
    ],
)
def test_evidence_target_contract_and_extra_identifiers(kind, present):
    from app.modules.risk.erm.domain import evidence_target

    evidence_target(kind, present)
    with pytest.raises(ValueError):
        evidence_target(kind, present | {"unexpected"})


def test_anomaly_links_preserve_version_score_without_confirming_fraud():
    from app.modules.risk.erm.domain import anomaly_evidence

    run = {
        "id": "run",
        "dataset_id": "dataset",
        "department_id": "department",
        "status": "succeeded",
        "model_version_id": "version",
        "result": {
            "invoice_ids": ["invoice", "normal"],
            "flagged": [True, False],
            "scores": [0.9, 0.1],
        },
    }
    result = anomaly_evidence(run, "dataset", "department", "invoice")
    assert result["score"] == 0.9 and result["model_version_id"] == "version"
    assert result["notice"] == "Unconfirmed anomaly recommendation"
    for key, bad in (("dataset_id", "other"), ("department_id", "other"), ("status", "queued")):
        with pytest.raises(PermissionError):
            anomaly_evidence(run | {key: bad}, "dataset", "department", "invoice")
    for invoice in ("normal", "unknown"):
        with pytest.raises(ValueError):
            anomaly_evidence(run, "dataset", "department", invoice)


@pytest.mark.parametrize(
    "config",
    [
        {"likelihood": "abcde"},
        {"likelihood": 1},
        {"impact": None},
        {"thresholds": "159"},
        {"categories": "x"},
        {"categories": ["financial"]},
        {"category_appetites": []},
        {"categories": {1: "Invalid key"}},
    ],
)
def test_malformed_configuration_containers_raise_validation_errors(config):
    with pytest.raises(ValueError):
        Policy(**config)
