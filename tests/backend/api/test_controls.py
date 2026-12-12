from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.core.database import get_session
from app.modules.risk.controls.access import Actor, allowed_run, can_review, principal


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/v1/controls"),
        ("get", "/api/v1/control-runs?dataset_id=00000000-0000-0000-0000-000000000001"),
        ("get", "/api/v1/control-exceptions/00000000-0000-0000-0000-000000000001/evidence"),
    ],
)
def test_controls_deny_untrusted_identity_headers(client, method, path):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    response = getattr(client, method)(path, headers={"X-User-ID": str(uuid4()), "X-Role": "admin"})
    assert response.status_code == 401


def test_registry_requires_identity_and_lists_twenty(client):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    client.app.dependency_overrides[principal] = lambda: Actor(uuid4(), "viewer", uuid4())
    response = client.get("/api/v1/controls")
    assert response.status_code == 200 and len(response.json()) == 20


def test_viewer_cannot_read_evidence(client):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    client.app.dependency_overrides[principal] = lambda: Actor(uuid4(), "viewer", uuid4())
    assert client.get(f"/api/v1/control-exceptions/{uuid4()}/evidence").status_code == 403


@pytest.mark.parametrize("role", ["admin", "analyst", "viewer"])
def test_only_independent_auditor_reviews(role):
    department = uuid4()
    job = SimpleNamespace(
        requested_by_id=uuid4(), parameters={"scope": {"department_id": str(department)}}
    )
    with pytest.raises(PermissionError):
        can_review(Actor(uuid4(), role, department), job)
    with pytest.raises(PermissionError):
        can_review(Actor(job.requested_by_id, "auditor", department), job)
    can_review(Actor(uuid4(), "auditor", department), job)
    with pytest.raises(PermissionError):
        allowed_run(Actor(uuid4(), "auditor", uuid4()), job)
