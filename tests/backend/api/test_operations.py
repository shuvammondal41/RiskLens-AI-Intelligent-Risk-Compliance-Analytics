from unittest.mock import MagicMock, patch
from uuid import UUID

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.database import SCHEMA_REVISION, get_session
from app.main import create_app


def test_liveness_never_opens_a_database_connection(client: TestClient) -> None:
    with patch.object(client.app.state.engine, "connect", side_effect=AssertionError("DB touched")):
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "risklens-api"}
    assert UUID(response.headers["X-Request-ID"])


def test_readiness_requires_vector_and_current_schema(client: TestClient) -> None:
    session = MagicMock()
    session.scalar.side_effect = ["0.8.1", SCHEMA_REVISION]
    client.app.dependency_overrides[get_session] = lambda: session
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
    assert session.execute.call_count == 1


def test_database_outage_is_sanitized(client: TestClient) -> None:
    session = MagicMock()
    session.execute.side_effect = OperationalError("secret SQL", {}, Exception("secret password"))
    client.app.dependency_overrides[get_session] = lambda: session
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "not_ready"
    assert "secret" not in response.text


def test_missing_vector_is_not_ready(client: TestClient) -> None:
    session = MagicMock()
    session.scalar.side_effect = [None, SCHEMA_REVISION]
    client.app.dependency_overrides[get_session] = lambda: session
    assert client.get("/api/v1/ready").status_code == 503


def test_stale_schema_is_not_ready(client: TestClient) -> None:
    session = MagicMock()
    session.scalar.side_effect = ["0.8.1", "older"]
    client.app.dependency_overrides[get_session] = lambda: session
    assert client.get("/api/v1/ready").status_code == 503


def test_swagger_and_openapi(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    spec = client.get("/openapi.json").json()
    assert {"/api/v1/health", "/api/v1/ready"} <= spec["paths"].keys()


def test_missing_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "http_404"
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_method_not_allowed_preserves_allow_header(client: TestClient) -> None:
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    assert "GET" in response.headers["Allow"]


def test_validation_does_not_echo_input(client: TestClient) -> None:
    @client.app.get("/test-validation")
    def validate(value: int) -> dict[str, int]:
        return {"value": value}

    response = client.get("/test-validation?value=private-input")
    assert response.status_code == 422
    assert "private-input" not in response.text
    assert response.json()["error"]["details"][0]["field"] == ["query", "value"]


def test_unexpected_errors_do_not_leak(client: TestClient) -> None:
    @client.app.get("/test-failure")
    def fail() -> None:
        raise RuntimeError("private connection string")

    response = client.get("/test-failure")
    assert response.status_code == 500
    assert "private" not in response.text
    assert response.headers["X-Request-ID"] == response.json()["error"]["request_id"]


def test_http_error_does_not_echo_arbitrary_detail(client: TestClient) -> None:
    @client.app.get("/test-http-error")
    def fail() -> None:
        raise HTTPException(503, "private infrastructure details")

    response = client.get("/test-http-error")
    assert response.status_code == 503
    assert "private" not in response.text


def test_development_cors_is_explicit(settings: Settings) -> None:
    settings.environment = "development"
    with TestClient(create_app(settings)) as client:
        allowed = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        denied = client.options(
            "/api/v1/health",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "PUT" in allowed.headers["access-control-allow-methods"]
    assert "access-control-allow-origin" not in denied.headers


def test_non_development_disables_cors(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert "access-control-allow-origin" not in response.headers


def test_shutdown_disposes_engine(settings: Settings) -> None:
    with patch("app.main.create_database") as factory:
        with TestClient(create_app(settings)):
            factory.return_value.dispose.assert_not_called()
        factory.return_value.dispose.assert_called_once()
