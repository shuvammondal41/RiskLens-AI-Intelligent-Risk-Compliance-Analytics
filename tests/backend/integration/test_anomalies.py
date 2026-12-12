"""Disposable database gates; not a substitute for model/worker integration acceptance."""

import os

import pytest
from sqlalchemy import inspect, text

from tests.backend.integration.test_migrations import disposable_database, migrate  # noqa: F401

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MIGRATION_TESTS") != "1", reason="Disposable PostgreSQL required"
    ),
]


def test_scoring_migration_upgrade_downgrade_reupgrade(disposable_database):  # noqa: F811
    engine = disposable_database
    migrate(engine, "head")
    assert {"anomaly_scoring_runs", "anomaly_reviews"} <= set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        assert not connection.scalar(
            text("SELECT has_table_privilege('risklens_app', 'anomaly_reviews', 'DELETE')")
        )
        assert not connection.scalar(
            text("SELECT has_table_privilege('risklens_app', 'anomaly_reviews', 'UPDATE')")
        )
    migrate(engine, "0006", downgrade=True)
    assert "anomaly_scoring_runs" not in inspect(engine).get_table_names()
    migrate(engine, "head")
    assert "anomaly_scoring_runs" in inspect(engine).get_table_names()
