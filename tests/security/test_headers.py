import pytest

from app.core.security_headers import security_headers


@pytest.mark.parametrize("path", ["/api/v1/auth/login", "/api/v1/users", "/not-found", "/docs"])
def test_production_headers(path):
    headers = security_headers("production", path)
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Cache-Control"] == "no-store"
    assert "unsafe-inline" not in headers["Content-Security-Policy"]
    assert headers["Strict-Transport-Security"].startswith("max-age=31536000")


def test_swagger_exception_is_development_only():
    assert "unsafe-inline" in security_headers("development", "/docs")["Content-Security-Policy"]
    assert (
        "unsafe-inline"
        not in security_headers("development", "/api/v1/users")["Content-Security-Policy"]
    )
