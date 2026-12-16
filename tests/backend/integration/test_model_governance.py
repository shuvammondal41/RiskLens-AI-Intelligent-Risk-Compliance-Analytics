"""Real PostgreSQL gates; no SQLite substitution or implied local execution."""

import os

import pytest
from sqlalchemy import inspect, text

from app.core.database import SCHEMA_REVISION
from tests.backend.integration.test_migrations import disposable_database, migrate  # noqa: F401

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MIGRATION_TESTS") != "1", reason="Disposable PostgreSQL required"
    ),
]


def test_governance_upgrade_empty_rollback_and_runtime_grants(disposable_database):  # noqa: F811
    engine = disposable_database
    migrate(engine, "head")
    assert {"model_governance", "model_governance_events", "model_issues"} <= set(
        inspect(engine).get_table_names()
    )
    with engine.connect() as connection:
        for privilege in ("UPDATE", "DELETE"):
            assert not connection.scalar(
                text(
                    "SELECT has_table_privilege('risklens_app',"
                    "'model_governance_events',:privilege)"
                ),
                {"privilege": privilege},
            )
        assert not connection.scalar(
            text("SELECT has_table_privilege('risklens_reader','model_governance','SELECT')")
        )
    migrate(engine, "0011", downgrade=True)
    assert "model_governance" not in inspect(engine).get_table_names()
    migrate(engine, "head")
    assert "model_governance" in inspect(engine).get_table_names()


def test_populated_governance_refuses_destructive_downgrade(disposable_database):  # noqa: F811
    from uuid import uuid4

    from sqlalchemy.exc import DBAPIError

    engine = disposable_database
    migrate(engine, "head")
    # Owner-only structural fixture, not a generated/trained model or valid login.
    with engine.begin() as connection:
        department = connection.scalar(
            text(
                "INSERT INTO departments (code,name) "
                "VALUES (:code,'Synthetic model team') RETURNING id"
            ),
            {"code": uuid4().hex},
        )
        owner = connection.scalar(
            text(
                "INSERT INTO users (email,display_name,password_hash,department_id) "
                "VALUES (:email,'Synthetic owner','inert-not-a-login-hash',:department) "
                "RETURNING id"
            ),
            {"email": uuid4().hex + "@synthetic.invalid", "department": department},
        )
        dataset = connection.scalar(
            text(
                "INSERT INTO dataset_generation_runs "
                "(name,version,seed,generator_version,schema_version,"
                "config_hash,reporting_start,reporting_end) "
                "VALUES (:name,1,42,'test','0012',:checksum,"
                "'2025-01-01','2025-01-31') RETURNING id"
            ),
            {"name": uuid4().hex, "checksum": "a" * 64},
        )
        registry = connection.scalar(
            text(
                "INSERT INTO model_registry (name,description) VALUES (:name,'Structural fixture') "
                "RETURNING id"
            ),
            {"name": uuid4().hex},
        )
        version = connection.scalar(
            text(
                "INSERT INTO model_versions (model_id,version,training_dataset_id,submitted_by_id,"
                "artifact_key,artifact_checksum,feature_schema) "
                "VALUES (:registry,1,:dataset,:owner,'inert-fixture',:checksum,'{}') RETURNING id"
            ),
            {"registry": registry, "dataset": dataset, "owner": owner, "checksum": "a" * 64},
        )
        connection.execute(
            text(
                "INSERT INTO model_governance "
                "(model_version_id,owner_id,department_id,state,revision,"
                "card,policy) VALUES (:version,:owner,:department,'experimental',1,'{}','{}')"
            ),
            {"version": version, "owner": owner, "department": department},
        )
    with pytest.raises(DBAPIError, match="reviewed retention plan"):
        migrate(engine, "0011", downgrade=True)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == SCHEMA_REVISION
        assert connection.scalar(text("SELECT count(*) FROM model_governance")) == 1
