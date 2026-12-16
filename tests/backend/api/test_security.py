"""HTTP boundary tests; require the actual FastAPI stack, not offline mocks of it."""

import secrets
from unittest.mock import MagicMock

import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.core.database import get_session
from app.modules.identity.api import CreateUser, LoginRequest


@pytest.mark.parametrize(
    "path",
    [
        "/users",
        "/auth/me",
        "/controls",
        "/risks",
        "/audits/engagements",
        "/data-quality/rules",
        "/reports/datasets",
        "/reports/risk-trends/export",
        "/transactions",
        "/anomalies/runs",
        "/audits/remediation",
        "/audit-logs",
    ],
)
def test_missing_or_spoofed_identity_denied(client, path):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    response = client.get("/api/v1" + path, headers={"X-User-ID": "admin", "X-Role": "admin"})
    assert response.status_code == 401
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("header", ["Basic admin", "Bearer invalid", "Bearer ", "Bearer a b"])
def test_malformed_bearer_denied_without_query(client, header):
    session = MagicMock()
    client.app.state.settings.auth_signing_key = SecretStr(secrets.token_hex(32))
    client.app.dependency_overrides[get_session] = lambda: session
    assert client.get("/api/v1/users", headers={"Authorization": header}).status_code == 401
    session.get.assert_not_called()


def test_login_origin_and_json_body_limits(client):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    body = {"email": "analyst@example.invalid", "password": "synthetic test fixture password"}
    assert (
        client.post(
            "/api/v1/auth/login", json=body, headers={"Origin": "https://attacker.invalid"}
        ).status_code
        == 403
    )
    response = client.post(
        "/api/v1/auth/login", content=b"x" * 16385, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 413
    assert response.headers["X-Frame-Options"] == "DENY"


@pytest.mark.parametrize("email", ["bad", "a\n@example.invalid", "a@", "x" * 321])
def test_invalid_email(email):
    with pytest.raises(ValidationError):
        LoginRequest(email=email, password="fixture password")


def test_user_mass_assignment_rejected():
    with pytest.raises(ValidationError):
        CreateUser(
            email="a@example.invalid",
            password="fixture password",
            display_name="Test",
            role="admin",
            is_demo=True,
        )


@pytest.mark.parametrize(
    "overrides",
    [
        {"auth_signing_key": None},
        {"auth_signing_key": "change-me"},
        {"db_password": "password"},
        {"cors_origins": ["http://localhost:5173"]},
    ],
)
def test_production_rejects_insecure_configuration(overrides):
    options = dict(
        environment="production",
        db_password=secrets.token_hex(32),
        auth_signing_key=secrets.token_hex(32),
        cors_origins=["https://risklens.example.invalid"],
    )
    options.update(overrides)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **options)


def test_chunked_workflow_request_is_bounded_before_parsing(client):
    response = client.post(
        "/api/v1/audits/findings",
        headers={"Content-Type": "application/json"},
        content=iter([b" " * 131072, b" " * 131072, b"{}"]),
    )
    assert response.status_code == 413
