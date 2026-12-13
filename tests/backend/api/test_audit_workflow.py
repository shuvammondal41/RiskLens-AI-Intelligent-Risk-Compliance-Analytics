from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.core.database import get_session
from app.modules.findings.workflow import api, service
from app.modules.risk.controls.access import Actor, principal


@pytest.mark.parametrize(
    "path",
    [
        "/engagements",
        "/engagements/{id}",
        "/findings/{id}",
        "/findings/{id}/history",
        "/findings/{id}/evidence",
    ],
)
def test_client_identity_headers_never_authorize_audit_endpoints(client, path):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    result = client.get(
        "/api/v1/audits" + path.replace("{id}", str(uuid4())),
        headers={"X-User-ID": str(uuid4()), "X-Role": "auditor"},
    )
    assert result.status_code == 401


def test_department_and_assignment_idor_hidden():
    from fastapi import HTTPException

    session = MagicMock()
    session.get.return_value = SimpleNamespace(department_id=uuid4())
    with pytest.raises(HTTPException) as error:
        service.engagement(session, Actor(uuid4(), "auditor", uuid4()), uuid4())
    assert error.value.status_code == 404


@pytest.mark.parametrize("percent", [True, 1.5, "100", -1, 101])
def test_task_progress_transport_is_strict(percent):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        api.ProgressRequest(version=1, progress=percent, rationale="Synthetic update")


def test_viewer_upload_denied_before_stream_consumption(client, monkeypatch):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    client.app.dependency_overrides[principal] = lambda: Actor(uuid4(), "viewer", uuid4())
    monkeypatch.setattr(service, "finding", lambda *args: (SimpleNamespace(), SimpleNamespace()))
    result = client.post(
        f"/api/v1/audits/findings/{uuid4()}/evidence",
        params={"version": 1, "filename": "proof.txt"},
        content=b"a" * 100,
        headers={"Content-Type": "text/plain"},
    )
    assert result.status_code == 403
