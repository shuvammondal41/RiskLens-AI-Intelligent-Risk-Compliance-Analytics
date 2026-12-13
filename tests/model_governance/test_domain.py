from datetime import date, timedelta

import pytest

from app.modules.model_governance import domain

TODAY = date(2025, 12, 1)


def evidence():
    return (
        {"records": 100, "precision": 0.5, "recall": 0.5, "false_positive_rate": 0.1},
        {
            "insufficient_data": False,
            "drift_detected": False,
            "features": {"amount": {"psi": 0.01}},
        },
    )


@pytest.mark.parametrize(
    "edge,target",
    [
        (("experimental", "submit"), "under_review"),
        (("under_review", "return"), "experimental"),
        (("under_review", "approve"), "approved"),
        (("approved", "deprecate"), "deprecated"),
        (("approved", "review_due"), "under_review"),
        (("deprecated", "resubmit"), "under_review"),
        (("experimental", "retire"), "retired"),
        (("under_review", "retire"), "retired"),
        (("approved", "retire"), "retired"),
        (("deprecated", "retire"), "retired"),
    ],
)
def test_all_legal_transitions_require_correct_role(edge, target):
    state, action = edge
    role = "analyst" if action in {"submit", "resubmit"} else "auditor"
    assert (
        domain.transition(state, action, role, "reviewer", {"author"}, "Synthetic review") == target
    )


@pytest.mark.parametrize("state", domain.STATES)
def test_retired_terminal_and_unknown_actions(state):
    with pytest.raises(ValueError):
        domain.transition(state, "magic_approve", "admin", "x", set(), "No bypass")
    with pytest.raises(ValueError):
        domain.transition("retired", "submit", "analyst", "x", set(), "No resurrection")


@pytest.mark.parametrize(
    "action,state",
    [("approve", "under_review"), ("deprecate", "approved"), ("retire", "experimental")],
)
def test_independence_and_administrator_cannot_self_approve(action, state):
    for role, actor in [("admin", "someone"), ("auditor", "historical-author")]:
        with pytest.raises(PermissionError):
            domain.transition(state, action, role, actor, {"historical-author"}, "Review")


def test_card_and_policy_validation():
    card = dict.fromkeys(domain.CARD_FIELDS, "Original synthetic context")
    card["training_date"] = "2025-01-01"
    domain.validate_card(card, TODAY)
    for invalid in (
        card | {"training_date": "2027-01-01"},
        card | {"limitations": " "},
        card | {"invented": "x"},
    ):
        with pytest.raises(ValueError):
            domain.validate_card(invalid, TODAY)
    assert domain.policy({}) == domain.DEFAULT_POLICY


@pytest.mark.parametrize(
    "invalid",
    [
        {"minimum_precision": float("nan")},
        {"minimum_recall": True},
        {"review_days": 0},
        {"maximum_psi": float("inf")},
        {"version": True},
        {"extra": 1},
    ],
)
def test_invalid_policy_cannot_weaken_guards(invalid):
    with pytest.raises(ValueError):
        domain.policy(invalid)


def test_measured_evidence_boundaries_and_blockers():
    evaluation, drift = evidence()
    rule = domain.policy({})
    domain.approval_checks(evaluation, drift, rule, TODAY, TODAY, TODAY, 0)
    for kwargs in (
        {"blockers": 1},
        {"evaluated_on": TODAY + timedelta(days=1)},
        {"monitored_on": TODAY - timedelta(days=91)},
    ):
        arguments = (
            dict(
                evaluation=evaluation,
                drift=drift,
                rule=rule,
                evaluated_on=TODAY,
                monitored_on=TODAY,
                today=TODAY,
                blockers=0,
            )
            | kwargs
        )
        with pytest.raises(ValueError):
            domain.approval_checks(**arguments)


@pytest.mark.parametrize(
    "key,value",
    [
        ("precision", None),
        ("precision", float("nan")),
        ("recall", 0.09),
        ("false_positive_rate", 0.51),
        ("records", 29),
    ],
)
def test_missing_or_failed_performance_evidence_rejects_approval(key, value):
    evaluation, drift = evidence()
    evaluation[key] = value
    with pytest.raises(ValueError):
        domain.approval_checks(evaluation, drift, domain.policy({}), TODAY, TODAY, TODAY, 0)


@pytest.mark.parametrize(
    "state,next_review,blockers",
    [
        ("experimental", TODAY + timedelta(days=1), 0),
        ("approved", TODAY, 0),
        ("approved", None, 0),
        ("approved", TODAY + timedelta(days=1), 1),
        ("deprecated", TODAY + timedelta(days=1), 0),
        ("retired", TODAY + timedelta(days=1), 0),
    ],
)
def test_scoring_fails_closed(state, next_review, blockers):
    with pytest.raises(PermissionError):
        domain.authorize_inference(state, next_review, TODAY, blockers)


def test_scoring_requires_fresh_approval_and_issues_independent_review():
    domain.authorize_inference("approved", TODAY + timedelta(days=1), TODAY, 0)
    assert (
        domain.issue_transition("incident", "open", "mitigate", "analyst", "owner", set(), "Plan")
        == "mitigating"
    )
    assert (
        domain.issue_transition(
            "risk", "mitigating", "accept", "auditor", "reviewer", {"owner"}, "Evidence"
        )
        == "accepted"
    )
    with pytest.raises(ValueError):
        domain.issue_transition(
            "incident", "open", "accept", "auditor", "reviewer", set(), "Cannot accept incident"
        )
    with pytest.raises(PermissionError):
        domain.issue_transition(
            "risk", "open", "resolve", "auditor", "owner", {"owner"}, "Self-review"
        )
    with pytest.raises(ValueError):
        domain.issue_transition(
            "risk", "resolved", "mitigate", "analyst", "owner", set(), "Terminal"
        )


def test_drift_not_equivalent_to_performance_and_threshold_equality():
    evaluation, drift = evidence()
    drift["features"]["amount"]["psi"] = 0.25
    with pytest.raises(ValueError, match="distribution"):
        domain.approval_checks(evaluation, drift, domain.policy({}), TODAY, TODAY, TODAY, 0)
