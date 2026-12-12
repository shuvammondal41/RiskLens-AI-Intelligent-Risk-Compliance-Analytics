from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.core.database import get_session
from app.modules.governance.service import get_upload
from app.modules.risk.controls.access import Actor, principal


@pytest.mark.parametrize(
    "path", ["/uploads", "/trends", "/uploads/{id}/lineage", "/validations/{id}/summary"]
)
def test_identity_headers_never_authorize(client, path):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    path = "/api/v1/data-quality" + path.replace("{id}", str(uuid4()))
    response = (
        client.get(path, headers={"X-User-ID": str(uuid4()), "X-Role": "admin"})
        if not path.endswith("/uploads")
        else client.post(
            path, params={"dataset_id": str(uuid4()), "filename": "sample.csv"}, content=b"a\n1\n"
        )
    )
    assert response.status_code == 401


@pytest.mark.parametrize("role", ["viewer", "auditor"])
def test_unauthorized_upload_blocked_before_body_parsing(client, role):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    client.app.dependency_overrides[principal] = lambda: Actor(uuid4(), role, uuid4())
    response = client.post(
        "/api/v1/data-quality/uploads",
        params={"dataset_id": str(uuid4()), "filename": "sample.csv"},
        content=b"malformed",
        headers={"Content-Type": "text/csv"},
    )
    assert response.status_code == 403


def test_department_idor_is_not_found():
    from fastapi import HTTPException

    session = MagicMock()
    session.get.return_value = SimpleNamespace(department_id=uuid4())
    with pytest.raises(HTTPException) as failure:
        get_upload(session, Actor(uuid4(), "analyst", uuid4()), uuid4())
    assert failure.value.status_code == 404


def test_oversize_upload(client):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    client.app.dependency_overrides[principal] = lambda: Actor(uuid4(), "admin", None)
    response = client.post(
        "/api/v1/data-quality/uploads",
        params={"dataset_id": str(uuid4()), "filename": "sample.csv"},
        content=b"x" * (5 * 1024 * 1024 + 1),
        headers={"Content-Type": "text/csv"},
    )
    assert response.status_code == 413
