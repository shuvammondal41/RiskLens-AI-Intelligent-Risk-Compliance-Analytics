import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError

from app.core.config import Settings
from app.core.database import SCHEMA_REVISION
from app.main import create_app

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_DB_TESTS") != "1", reason="Set RUN_DB_TESTS=1 with migrated PostgreSQL"
    ),
]


def test_postgresql_vector_schema_and_runtime_privileges() -> None:
    settings = Settings()
    engine = create_engine(settings.database_url())
    try:
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT '[1,2,3]'::vector <-> '[1,2,4]'::vector")) == 1
            assert (
                connection.scalar(text("SELECT version_num FROM alembic_version"))
                == SCHEMA_REVISION
            )
            with pytest.raises(ProgrammingError):
                connection.execute(text("CREATE TABLE forbidden_runtime_ddl (id integer)"))
    finally:
        engine.dispose()


def test_actual_database_readiness() -> None:
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/ready").status_code == 200
