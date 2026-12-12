from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.core.database import get_session
from app.modules.intelligence.anomalies.service import enqueue, get_run
from app.modules.risk.controls.access import Actor


@pytest.mark.parametrize("path", ["/score", "/batch", "/runs/{id}", "/models/{id}/evaluation"])
def test_identity_headers_cannot_authorize_anomaly_routes(client, path):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    path = "/api/v1/anomalies" + path.replace("{id}", str(uuid4()))
    method = client.post if path.endswith(("/score", "/batch")) else client.get
    response = method(path, headers={"X-User-ID": str(uuid4()), "X-Role": "admin"})
    assert response.status_code == 401


@pytest.mark.parametrize("role", ["viewer", "auditor"])
def test_nonwriters_denied_before_model_loading(role):
    session = MagicMock()
    with pytest.raises(PermissionError):
        enqueue(session, Actor(uuid4(), role, uuid4()), uuid4(), uuid4(), [uuid4()], False)
    session.get.assert_not_called()


def test_run_scope_cannot_be_bypassed():
    session = MagicMock()
    session.get.return_value = SimpleNamespace(department_id=uuid4())
    with pytest.raises(PermissionError):
        get_run(session, Actor(uuid4(), "analyst", uuid4()), uuid4())
