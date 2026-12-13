from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.core.database import get_session
from app.modules.model_governance import service
from app.modules.model_governance.api import Action, Enrollment
from app.modules.risk.controls.access import Actor


@pytest.mark.parametrize(
    "suffix",
    [
        "/models",
        "/versions/{id}/card",
        "/versions/{id}/evaluations",
        "/versions/{id}/drift",
        "/versions/{id}/approvals",
        "/versions/{id}/risks",
    ],
)
def test_governance_requires_real_identity(client, suffix):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    response = client.get(
        "/api/v1/model-governance" + suffix.replace("{id}", str(uuid4())),
        headers={"X-Role": "admin", "X-User-ID": str(uuid4())},
    )
    assert response.status_code == 401


def test_cross_department_and_missing_version_not_disclosed():
    actor = Actor(uuid4(), "analyst", uuid4())
    session = MagicMock()
    session.get.return_value = SimpleNamespace(feature_schema={"department_ids": [str(uuid4())]})
    with pytest.raises(HTTPException) as error:
        service.version(session, actor, uuid4())
    assert error.value.status_code == 404
    session.get.return_value = None
    with pytest.raises(HTTPException) as error:
        service.version(session, actor, uuid4())
    assert error.value.status_code == 404


def test_stale_revision_rejects_before_mutation_and_unmanaged_not_inferred():
    session = MagicMock()
    actor = Actor(uuid4(), "admin", None)
    item = SimpleNamespace(feature_schema={"department_ids": []})
    session.get.return_value = item
    session.scalar.return_value = SimpleNamespace(revision=2)
    with pytest.raises(HTTPException) as error:
        service.profile(session, actor, uuid4(), 1)
    assert error.value.status_code == 409
    session.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        service.profile(session, actor, uuid4())
    assert error.value.status_code == 404
    session.add.assert_not_called()


def test_cannot_supply_reviewer_identity_or_arbitrary_approval_state():
    with pytest.raises(ValidationError):
        Action(revision=1, action="approve", rationale="Attempt", actor_id=str(uuid4()))
    with pytest.raises(ValidationError):
        Action(revision=1, action="auto_approve", rationale="Attempt")
    with pytest.raises(ValidationError):
        Enrollment(owner_id=uuid4(), card={}, rationale="Missing context")


def test_approval_binds_evidence_and_writes_history_atomically(monkeypatch):
    from datetime import UTC, datetime

    from app.core.enums import ModelStatus
    from app.modules.model_governance import domain

    session = MagicMock()
    actor = Actor(uuid4(), "auditor", uuid4())
    item = SimpleNamespace(
        id=uuid4(),
        submitted_by_id=uuid4(),
        training_dataset_id=uuid4(),
        artifact_checksum="a" * 64,
        feature_schema={},
    )
    card = dict.fromkeys(domain.CARD_FIELDS, "Original synthetic documentation")
    card["training_date"] = "2025-01-01"
    row = SimpleNamespace(
        id=uuid4(),
        owner_id=uuid4(),
        department_id=actor.department_id,
        state="under_review",
        revision=2,
        card=card,
        policy=domain.policy({}),
        next_review=None,
        approved_digest=None,
    )
    monkeypatch.setattr(service, "profile", lambda *args: (item, row))
    monkeypatch.setattr(service, "contributors", lambda *args: {str(item.submitted_by_id)})
    monkeypatch.setattr(service, "active_owner", lambda *args: None)
    monkeypatch.setattr(service, "blockers", lambda *args: 0)
    evaluation = SimpleNamespace(
        id=uuid4(),
        model_version_id=item.id,
        dataset_id=item.training_dataset_id,
        status="pass",
        evaluated_by_id=uuid4(),
        evaluated_at=datetime.now(UTC),
        metrics={
            "model": {
                "test": {
                    "records": 100,
                    "precision": 0.5,
                    "recall": 0.5,
                    "false_positive_rate": 0.1,
                },
                "explanation_sample": {"method": "train_median_replacement"},
            }
        },
    )
    drift = SimpleNamespace(
        id=uuid4(),
        model_version_id=item.id,
        baseline_dataset_id=item.training_dataset_id,
        reported_at=datetime.now(UTC),
        metrics={
            "source": "canonical_database",
            "department_id": str(actor.department_id),
            "insufficient_data": False,
            "drift_detected": False,
            "features": {"log_amount": {"psi": 0.01}},
        },
    )
    session.get.side_effect = [evaluation, drift]
    result = service.act(
        session,
        actor,
        item.id,
        2,
        "approve",
        "Independent evidence review",
        evaluation.id,
        drift.id,
    )
    assert result.state == "approved" and result.revision == 3
    assert result.approved_digest == service.approval_digest(item, row)
    assert item.status == ModelStatus.APPROVED and item.approved_by_id == actor.id
    assert session.add.call_count == 2  # Event and audit; service never commits partial changes.
    session.commit.assert_not_called()


def test_failed_audit_commit_rolls_back_governance_mutation():
    from app.modules.model_governance.api import mutation

    session = MagicMock()
    session.commit.side_effect = RuntimeError("Synthetic write failure")
    with pytest.raises(RuntimeError):
        mutation(session, lambda: {"state": "approved"})
    session.rollback.assert_called_once()
