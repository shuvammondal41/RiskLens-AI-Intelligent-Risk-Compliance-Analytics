from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.modules.findings.workflow.domain import (
    Context,
    money,
    overdue,
    progress,
    transition,
    verify_task,
)
from app.modules.findings.workflow.sample import generate


def context(**changes):
    return replace(
        Context(
            "draft",
            "author",
            "auditor",
            "author",
            "owner",
            assigned_auditor=True,
            evidence_count=1,
            responses=1,
            tasks=1,
            submitted_tasks=1,
            verified_tasks=1,
            closure_evidence=True,
            contributors=frozenset({"owner"}),
        ),
        **changes,
    )


@pytest.mark.parametrize(
    "state,action,role,actor,expected",
    [
        ("draft", "submit", "auditor", "author", "under_review"),
        ("under_review", "approve", "auditor", "reviewer", "approved"),
        ("under_review", "return_to_draft", "auditor", "reviewer", "draft"),
        ("approved", "start_remediation", "analyst", "owner", "remediation_in_progress"),
        ("remediation_in_progress", "request_validation", "analyst", "owner", "validation"),
        ("validation", "return_for_remediation", "auditor", "reviewer", "remediation_in_progress"),
        ("validation", "close", "auditor", "reviewer", "closed"),
    ],
)
def test_allowed_state_transitions(state, action, role, actor, expected):
    assert transition(context(status=state, role=role, actor_id=actor), action) == expected


@pytest.mark.parametrize(
    "state", ["approved", "remediation_in_progress", "validation", "closed", "open", "in_review"]
)
def test_skipping_review_or_changing_legacy_and_closed_records_rejected(state):
    with pytest.raises(ValueError):
        transition(context(status=state), "submit")


@pytest.mark.parametrize("role", ["admin", "analyst", "viewer", "unknown"])
def test_only_assigned_auditors_can_submit_and_approve(role):
    with pytest.raises(PermissionError):
        transition(context(role=role), "submit")
    with pytest.raises(PermissionError):
        transition(context(status="under_review", role=role, actor_id="reviewer"), "approve")


@pytest.mark.parametrize("actor", ["author", "owner", "past-remediator"])
def test_independent_reviewer_cannot_be_author_owner_or_past_contributor_after_role_change(actor):
    ctx = context(status="validation", actor_id=actor, contributors=frozenset({"past-remediator"}))
    with pytest.raises(PermissionError):
        transition(ctx, "close")
    with pytest.raises(PermissionError):
        verify_task(ctx, "owner", 100, True, True)


@pytest.mark.parametrize(
    "change", [{"complete_profile": False}, {"evidence_count": 0}, {"responses": 0}]
)
def test_submission_requires_complete_report_evidence_and_genuine_management_response(change):
    with pytest.raises(ValueError):
        transition(context(**change), "submit")


@pytest.mark.parametrize("change", [{"tasks": 0}, {"submitted_tasks": 0}])
def test_management_cannot_request_validation_before_all_tasks_submitted(change):
    with pytest.raises(ValueError):
        transition(
            context(status="remediation_in_progress", role="analyst", actor_id="owner", **change),
            "request_validation",
        )


@pytest.mark.parametrize(
    "change",
    [{"tasks": 0}, {"verified_tasks": 0}, {"closure_evidence": False}, {"assigned_auditor": False}],
)
def test_premature_closure_and_unassigned_review_rejected(change):
    with pytest.raises((ValueError, PermissionError)):
        transition(context(status="validation", actor_id="reviewer", **change), "close")


@pytest.mark.parametrize("percent,evidence", [(0, False), (50, False), (100, True)])
def test_valid_task_progress(percent, evidence):
    progress(
        "analyst",
        "assignee",
        "assignee",
        "owner",
        "remediation_in_progress",
        "in_progress",
        percent,
        evidence,
    )


@pytest.mark.parametrize("percent", [-1, 101, True, 1.5])
def test_invalid_progress_values(percent):
    with pytest.raises(ValueError):
        progress(
            "analyst",
            "owner",
            "assignee",
            "owner",
            "remediation_in_progress",
            "open",
            percent,
            True,
        )


def test_task_permission_completion_and_verification_guards():
    with pytest.raises(ValueError):
        progress(
            "analyst", "owner", "assignee", "owner", "remediation_in_progress", "open", 100, False
        )
    for role, actor in (("auditor", "assignee"), ("analyst", "unassigned"), ("admin", "owner")):
        with pytest.raises(PermissionError):
            progress(role, actor, "assignee", "owner", "remediation_in_progress", "open", 20, False)
    with pytest.raises(ValueError):
        progress("analyst", "owner", "owner", "owner", "validation", "completed", 100, True)
    ctx = context(status="validation", actor_id="reviewer")
    verify_task(ctx, "owner", 100, True, True)
    for percent, submitted, evidence in ((99, True, True), (100, False, True), (100, True, False)):
        with pytest.raises(ValueError):
            verify_task(ctx, "owner", percent, submitted, evidence)
    with pytest.raises(PermissionError):
        verify_task(ctx, "reviewer", 100, True, True)


@pytest.mark.parametrize(
    "value,currency", [("0.0001", "USD"), ("9999999999999999.9999", "GBP"), (None, None)]
)
def test_currency_estimate_precision_and_explicit_unknown(value, currency):
    assert money(value, currency) == (Decimal(value) if value is not None else None)


@pytest.mark.parametrize(
    "value,currency",
    [
        ("NaN", "USD"),
        ("Infinity", "USD"),
        ("-1", "USD"),
        ("1.00001", "USD"),
        ("10000000000000000", "USD"),
        (0.1, "USD"),
        (True, "USD"),
        ("1", None),
        (None, "USD"),
        ("1", "usd"),
    ],
)
def test_invalid_financial_estimates(value, currency):
    with pytest.raises(ValueError):
        money(value, currency)


def test_overdue_boundary_and_verified_closure():
    due = date(2025, 2, 28)
    assert not overdue(due, due, False)
    assert overdue(due, date(2025, 3, 1), False)
    assert not overdue(due, date(2025, 3, 1), True)


def test_actual_control_detection_to_shared_audit_lifecycle_and_seed_reproducibility():
    first = generate(42)
    assert first == generate(42)
    assert first["engagements"][0]["id"] != generate(43)["engagements"][0]["id"]
    assert first["detected_exceptions"] == {"RC-001": 2, "RC-003": 1}
    assert len(first["engagements"]) == 2
    assert first["domain_verification"]["trace"] == [
        "draft",
        "under_review",
        "approved",
        "remediation_in_progress",
        "validation",
        "closed",
    ]
    assert first["domain_verification"]["premature_closure_blocked"]
    assert first["not_loaded_to_database"]


def test_closure_evidence_must_follow_latest_task_verification_version():
    from app.modules.findings.workflow.domain import validation_fresh

    assert validation_fresh(10, 10) and validation_fresh(11, 10)
    assert not validation_fresh(9, 10)
    assert not validation_fresh(None, 10) and not validation_fresh(10, None)
    assert not validation_fresh(True, 1) and not validation_fresh(0, 0)
