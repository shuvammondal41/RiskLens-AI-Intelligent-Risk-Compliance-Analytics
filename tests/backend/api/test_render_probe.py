import secrets
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.core.database import SCHEMA_REVISION, get_session
from app.main import create_app
from app.render_probe import create_probe, probes_only


@pytest.fixture
def probe_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in {
        "ENVIRONMENT": "production",
        "DB_USER": "risklens_app",
        "DB_NAME": "risklens",
        "DB_PORT": "5432",
        "DB_HOST": "ep-example.c-6.ap-southeast-1.aws.neon.tech",
        "DB_PASSWORD": secrets.token_hex(24),
        "AUTH_SIGNING_KEY": secrets.token_hex(32),
        "CORS_ORIGINS": '["https://example.invalid"]',
        "PGSSLMODE": "verify-full",
        "PGSSLROOTCERT": "/etc/ssl/certs/ca-certificates.crt",
        "RAG_PROVIDER": "offline",
        "RAG_ALLOW_EXTERNAL": "false",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("MIGRATION_PASSWORD", raising=False)
    # Do not read a developer's .env or inherit the test stack's migration credentials.
    monkeypatch.setattr("app.render_probe.Settings", lambda: Settings(_env_file=None))


def test_probe_restricts_ingress(probe_env: None) -> None:
    with TestClient(create_probe(), base_url="https://example.invalid") as client:
        assert client.get("/api/v1/health").json() == {"status": "ok", "service": "risklens-api"}
        for path in (
            "/",
            "/docs",
            "/openapi.json",
            "/api/v1/auth/me",
            "/api/v1/health/",
            "/api/v1/%68ealth",
            "/api/v1/ready/extra",
            "/api/v1/users",
        ):
            assert client.get(path, headers={"X-Forwarded-Proto": "https"}).status_code == 404
        for method in ("POST", "HEAD", "OPTIONS", "PUT", "DELETE"):
            assert client.request(method, "/api/v1/ready").status_code == 404
        with pytest.raises(WebSocketDisconnect), client.websocket_connect("/api/v1/health"):
            pytest.fail("WebSocket accepted")


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("ENVIRONMENT", "development"),
        ("DB_HOST", "ep-example.us-east-2.aws.neon.tech"),
        ("DB_HOST", "ep-example-pooler.c-6.ap-southeast-1.aws.neon.tech"),
        ("DB_HOST", "ep-example.ap-southeast-1.aws.neon.tech.invalid"),
        ("DB_USER", "risklens_owner"),
        ("DB_NAME", "neondb"),
        ("DB_PORT", "6000"),
        ("MIGRATION_PASSWORD", secrets.token_hex(24)),
        ("PGSSLMODE", "require"),
        ("PGSSLROOTCERT", ""),
        ("RAG_ALLOW_EXTERNAL", "true"),
        ("RAG_PROVIDER", "openai"),
    ],
)
def test_probe_refuses_unsafe_settings(
    probe_env: None, monkeypatch: pytest.MonkeyPatch, key: str, value: str
) -> None:
    monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError, match="Invalid Render probe configuration"):
        create_probe()


def test_probe_passes_through_readiness(settings: Settings) -> None:
    app = create_app(settings)
    session = MagicMock()
    session.scalar.side_effect = ["0.8.7", SCHEMA_REVISION, None, SCHEMA_REVISION]
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(probes_only(app)) as client:
        assert client.get("/api/v1/ready").json() == {"status": "ready"}
        assert client.get("/api/v1/ready").status_code == 503
