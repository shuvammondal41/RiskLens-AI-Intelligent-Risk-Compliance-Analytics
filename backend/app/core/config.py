from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    auth_signing_key: SecretStr | None = None
    access_token_minutes: int = Field(default=5, ge=1, le=15)
    refresh_token_hours: int = Field(default=8, ge=1, le=24)

    @model_validator(mode="after")
    def secure_auth_configuration(self) -> Self:
        key = self.auth_signing_key.get_secret_value() if self.auth_signing_key else ""
        if key and (
            len(key) != 64
            or any(char not in "0123456789abcdef" for char in key)
            or len(set(key)) < 12
        ):
            raise ValueError(
                "AUTH_SIGNING_KEY must be a unique random 32-byte lowercase hex secret"
            )
        if self.environment == "production":
            if (
                not key
                or not self.cors_origins
                or any(not origin.startswith("https://") for origin in self.cors_origins)
            ):
                raise ValueError(
                    "Production requires a strong signing key and explicit HTTPS origins"
                )
            for secret in (self.db_password, self.migration_password):
                if secret and (
                    len(secret.get_secret_value()) < 24 or len(set(secret.get_secret_value())) < 8
                ):
                    raise ValueError("Production database credentials must be strong and unique")
        return self

    rag_provider: Literal["offline", "openai", "gemini"] = "offline"
    rag_allow_external: bool = False
    openai_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    rag_embedding_model: str = ""
    rag_generation_model: str = ""
    rag_embedding_dimensions: int = Field(default=768, ge=64, le=3072)

    ml_artifact_root: str = "reports/generated/ml-models"
    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    db_host: str = "localhost"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = "risklens"
    db_user: str = "risklens_app"
    db_password: SecretStr
    migration_user: str = "risklens_owner"
    migration_password: SecretStr | None = None
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @field_validator("db_password", "migration_password")
    @classmethod
    def nonempty_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and not value.get_secret_value().strip():
            raise ValueError("A nonempty password is required")
        return value

    @field_validator("cors_origins")
    @classmethod
    def explicit_origins(cls, origins: list[str]) -> list[str]:
        from urllib.parse import urlsplit

        for origin in origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path
                or parsed.query
                or parsed.fragment
                or "*" in origin
            ):
                raise ValueError("CORS origins must be explicit HTTP(S) origins without paths")
        return origins

    def database_url(self, *, migration: bool = False) -> URL:
        password = self.migration_password if migration else self.db_password
        if password is None:
            raise ValueError("MIGRATION_PASSWORD is required for migrations")
        return URL.create(
            "postgresql+psycopg",
            username=self.migration_user if migration else self.db_user,
            password=password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )
