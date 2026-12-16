import json
import logging

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging import JsonFormatter


def test_settings_use_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DB_PASSWORD", "test-only-placeholder")
    monkeypatch.setenv("DB_PORT", "5439")
    monkeypatch.setenv("CORS_ORIGINS", '["http://localhost:5174"]')
    settings = Settings(_env_file=None)
    assert settings.db_port == 5439
    assert settings.cors_origins == ["http://localhost:5174"]
    assert "test-only-placeholder" not in repr(settings)


def test_empty_password_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, db_password="")


def test_wildcard_cors_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, db_password="test-only-placeholder", cors_origins=["*"])


def test_password_special_characters_are_not_parsed_as_url() -> None:
    settings = Settings(_env_file=None, db_password="test:@/#?")
    assert settings.database_url().password == "test:@/#?"


def test_migration_credentials_are_separate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MIGRATION_PASSWORD", raising=False)
    settings = Settings(_env_file=None, db_password="runtime-test")
    with pytest.raises(ValueError, match="MIGRATION_PASSWORD"):
        settings.database_url(migration=True)
    migration = Settings(
        _env_file=None, db_password="runtime-test", migration_password="owner-test"
    )
    assert migration.database_url(migration=True).username == "risklens_owner"
    assert migration.database_url().username == "risklens_app"


def test_json_log_excludes_sensitive_extras() -> None:
    record = logging.LogRecord("risklens", logging.INFO, "", 0, "request_completed", (), None)
    record.request_id = "safe-id"
    record.password = "private-password"
    record.url = "/?token=private-token"
    payload = JsonFormatter().format(record)
    assert json.loads(payload)["request_id"] == "safe-id"
    assert "private" not in payload
