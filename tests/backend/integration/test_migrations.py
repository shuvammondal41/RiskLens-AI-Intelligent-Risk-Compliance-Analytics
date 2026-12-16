"""Creates/drops only a uniquely named disposable DB; never downgrades the application DB."""

import os
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from pydantic import SecretStr
from sqlalchemy import URL, Engine, create_engine, inspect, text

from app.core.config import Settings
from app.core.database import SCHEMA_REVISION
from app.models import Base

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MIGRATION_TESTS") != "1",
        reason="RUN_MIGRATION_TESTS=1 requires explicit disposable database privileges",
    ),
]


class MigrationTestSettings(Settings):
    postgres_password: SecretStr


@pytest.fixture
def disposable_database() -> Iterator[Engine]:
    settings = MigrationTestSettings()
    name = f"risklens_test_{uuid4().hex}"
    admin = create_engine(
        URL.create(
            "postgresql+psycopg",
            username="risklens_bootstrap",
            password=settings.postgres_password.get_secret_value(),
            host=settings.db_host,
            port=settings.db_port,
            database="postgres",
        ),
        isolation_level="AUTOCOMMIT",
        hide_parameters=True,
    )
    owner = None
    created = False
    try:
        with admin.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}" OWNER risklens_owner'))
            created = True
        setup = create_engine(admin.url.set(database=name), hide_parameters=True)
        try:
            with setup.begin() as connection:
                for sql in (
                    "CREATE EXTENSION vector",
                    "REVOKE CREATE ON SCHEMA public FROM PUBLIC",
                    "GRANT USAGE ON SCHEMA public TO risklens_app, risklens_reader",
                    "ALTER DEFAULT PRIVILEGES FOR ROLE risklens_owner IN SCHEMA public "
                    "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO risklens_app",
                    "ALTER DEFAULT PRIVILEGES FOR ROLE risklens_owner IN SCHEMA public "
                    "GRANT SELECT ON TABLES TO risklens_reader",
                ):
                    connection.execute(text(sql))
        finally:
            setup.dispose()
        owner = create_engine(
            settings.database_url(migration=True).set(database=name), hide_parameters=True
        )
        yield owner
    finally:
        if owner is not None:
            owner.dispose()
        if created:
            with admin.connect() as connection:
                # Identifier is generated UUID hex, never caller-supplied database input.
                connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
        admin.dispose()


def migrate(engine: Engine, target: str, *, downgrade: bool = False) -> None:
    config = Config(str(Path(__file__).parents[3] / "alembic.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        (command.downgrade if downgrade else command.upgrade)(config, target)


def test_clean_upgrade_schema_parity_and_rollback(disposable_database: Engine) -> None:
    engine = disposable_database
    migrate(engine, "head")
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == SCHEMA_REVISION
        assert set(inspect(connection).get_table_names()) == set(Base.metadata.tables) | {
            "alembic_version"
        }
        assert connection.scalar(text("SELECT count(*) FROM roles")) == 4
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []
        for table in Base.metadata.tables.values():
            actual_fks = inspect(connection).get_foreign_keys(table.name)
            assert len(actual_fks) == len(table.foreign_key_constraints)
            assert {index["name"] for index in inspect(connection).get_indexes(table.name)} >= {
                index.name for index in table.indexes
            }
            assert {
                check["name"] for check in inspect(connection).get_check_constraints(table.name)
            } >= {
                check.name
                for check in table.constraints
                if check.__class__.__name__ == "CheckConstraint"
            }
    migrate(engine, "0002", downgrade=True)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM roles")) == 0
    migrate(engine, "0001", downgrade=True)
    with engine.connect() as connection:
        assert inspect(connection).get_table_names() == ["alembic_version"]
        assert connection.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'"))
    migrate(engine, "head")
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM roles")) == 4


def test_reporting_upgrade_removes_legacy_and_future_table_grants(disposable_database):
    engine = disposable_database
    migrate(engine, "0014")
    with engine.connect() as connection:
        assert connection.scalar(
            text("SELECT has_table_privilege('risklens_reader','users','SELECT')")
        )
    migrate(engine, "head")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE qa_new_table (id integer)"))
        for table in ("users", "qa_new_table", "alembic_version"):
            assert not connection.scalar(
                text("SELECT has_table_privilege('risklens_reader',:table,'SELECT')"),
                {"table": table},
            )
        assert connection.scalar(
            text("SELECT has_table_privilege('risklens_reader','bi_transaction_analysis','SELECT')")
        )
