"""Opt-in disposable PostgreSQL gate; never run downgrade against the application DB."""

import os
from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app import models
from app.core.config import Settings
from app.modules.governance.parsing import parse
from app.modules.governance.quality import FIELDS, Policy
from app.modules.governance.service import run_validation, store_upload
from app.modules.risk.controls.access import Actor
from tests.backend.integration.test_migrations import disposable_database, migrate  # noqa: F401

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MIGRATION_TESTS") != "1", reason="Disposable PostgreSQL privileges required"
    ),
]


def test_preserved_upload_rejection_dedup_and_migration_rollback(disposable_database):  # noqa: F811
    engine = disposable_database
    migrate(engine, "head")
    factory = sessionmaker(engine, expire_on_commit=False)
    uid, did = uuid4(), uuid4()
    actor = Actor(uid, "admin", None)
    with factory.begin() as session:
        session.add(
            models.User(
                id=uid,
                email=f"{uid}@example.invalid",
                display_name="Synthetic",
                password_hash="not-a-login-hash",
            )
        )
        session.flush()
        session.add(
            models.DatasetGenerationRun(
                id=did,
                name=f"quality-{did}",
                version=1,
                seed=0,
                generator_version="test",
                schema_version="0006",
                config_hash="a" * 64,
                config={},
                status="ready",
                reporting_start=date(2025, 1, 1),
                reporting_end=date(2025, 12, 31),
                output_checksum="b" * 64,
                record_count=0,
                completed_at=datetime.now(UTC),
            )
        )
    values = [
        "source-1",
        "INV-1",
        str(uuid4()),
        "",
        "",
        str(uuid4()),
        "bad-date",
        "2025-12-31",
        "USD",
        "1.1234",
        "0",
        "0",
        "1.1234",
    ]
    data = (",".join(FIELDS) + "\n" + ",".join(values) + "\n").encode()
    with factory() as session:
        upload_id = store_upload(
            session, actor, did, data, "sample.csv", parse(data, "sample.csv", "text/csv")
        )
    with factory() as session:
        upload = session.get(models.IngestionUpload, upload_id)
        assert upload.content == data and upload.rows[0]["gross_amount"] == "1.1234"
        first = run_validation(session, actor, upload, Policy(as_of="2025-12-31"))
        first_id = first.id
        assert first.report["rejected_records"] == 1
        assert first.report["rules"]["DQ-004"]["failed"] == 1
    with factory() as session:
        upload = session.get(models.IngestionUpload, upload_id)
        second = run_validation(session, actor, upload, Policy(as_of="2025-12-31"))
        assert second.id == first_id
    runtime = create_engine(
        Settings().database_url().set(database=engine.url.database), hide_parameters=True
    )
    try:
        with runtime.begin() as connection:
            for table in (
                "ingestion_uploads",
                "quality_validation_runs",
                "quality_exception_reviews",
            ):
                with pytest.raises(DBAPIError), connection.begin_nested():
                    connection.execute(text(f"DELETE FROM {table}"))
    finally:
        runtime.dispose()
    migrate(engine, "0005", downgrade=True)
    migrate(engine, "head")
