from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.core.database import get_session
from app.modules.risk.controls.access import Actor, principal
from app.modules.risk.erm.api import AssessmentRequest, EvidenceRequest
from app.modules.risk.erm.service import get_risk


@pytest.mark.parametrize(
    "path",
    ["/risks", "/risk-policies/template", "/risks/{id}", "/risks/heatmap", "/risks/{id}/history"],
)
def test_risk_routes_do_not_trust_identity_headers(client, path):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    response = client.get(
        "/api/v1" + path.replace("{id}", str(uuid4())),
        headers={"X-Role": "admin", "X-User-ID": str(uuid4())},
    )
    assert response.status_code == 401


def test_cross_department_risk_hidden_and_stale_version_rejected():
    from types import SimpleNamespace

    from fastapi import HTTPException

    session = MagicMock()
    actor = Actor(uuid4(), "analyst", uuid4())
    row = SimpleNamespace(department_id=uuid4(), lock_version=3)
    session.get.return_value = row
    with pytest.raises(HTTPException) as error:
        get_risk(session, actor, uuid4())
    assert error.value.status_code == 404
    row.department_id = actor.department_id
    session.scalar.return_value = row
    with pytest.raises(HTTPException) as error:
        get_risk(session, actor, uuid4(), 2)
    assert error.value.status_code == 409


@pytest.mark.parametrize(
    "data",
    [
        {"kind": "note", "violation_id": uuid4()},
        {"kind": "anomaly", "anomaly_run_id": uuid4()},
        {"kind": "audit"},
        {"kind": "control", "violation_id": uuid4(), "invoice_id": uuid4()},
    ],
)
def test_evidence_kind_requires_exact_target(data):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        EvidenceRequest(version=1, description="Original synthetic evidence", **data)


@pytest.mark.parametrize("bad", [True, 1.5, "3", 0, 6])
def test_transport_does_not_coerce_likelihood_ratings(bad):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        AssessmentRequest(
            version=1,
            rationale="Judgment",
            likelihood=bad,
            financial_impact=2,
            operational_impact=1,
            effectiveness="0",
        )


def test_viewer_cannot_create_policies(client):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    client.app.dependency_overrides[principal] = lambda: Actor(uuid4(), "viewer", uuid4())
    assert client.post("/api/v1/risk-policies", json={"configuration": {}}).status_code == 403


@pytest.mark.parametrize("kind", ["control", "anomaly"])
def test_missing_evidence_run_fails_before_link_or_audit_write(monkeypatch, kind):
    from types import SimpleNamespace

    from app.modules.risk.erm import service

    session = MagicMock()
    risk = SimpleNamespace(dataset_id=uuid4(), department_id=uuid4())
    actor = Actor(uuid4(), "analyst", risk.department_id)
    monkeypatch.setattr(service, "context", lambda *args: (None, None))
    monkeypatch.setattr(service, "transition", lambda *args: None)
    monkeypatch.setattr(service, "evidence_ids", lambda *args: [])
    data = {"kind": kind, "description": "Synthetic source verification"}
    if kind == "control":
        data["violation_id"] = uuid4()
        violation = SimpleNamespace(dataset_id=risk.dataset_id, run_id=uuid4())
        session.get.side_effect = [violation, None]
    else:
        data.update(anomaly_run_id=uuid4(), invoice_id=uuid4())
        session.get.return_value = None
    with pytest.raises(PermissionError, match="run not accessible"):
        service.link_evidence(session, actor, risk, data, uuid4())
    session.add.assert_not_called()
    session.flush.assert_not_called()
