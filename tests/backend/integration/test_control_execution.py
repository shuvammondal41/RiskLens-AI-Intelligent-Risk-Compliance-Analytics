"""Real PostgreSQL execution/rollback gate; fixture DB is uniquely named and disposable."""

import os
from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app import models
from app.core.config import Settings
from app.modules.risk.controls.access import Actor
from app.modules.risk.controls.engine import Scope
from app.modules.risk.controls.service import enqueue, load_snapshot, worker_once
from tests.backend.integration.test_migrations import disposable_database, migrate  # noqa: F401

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MIGRATION_TESTS") != "1",
        reason="Disposable database privileges explicitly required",
    ),
]


def test_queue_deduplicates_and_publishes_atomic_results(disposable_database):  # noqa: F811
    # Credentials and disposable-database opt-in are enforced by the imported fixture.
    engine = disposable_database
    migrate(engine, "head")
    factory = sessionmaker(engine, expire_on_commit=False)
    dept, user, dataset, vendor, invoice = [uuid4() for _ in range(5)]
    actor = Actor(user, "admin", None)
    with factory.begin() as session:
        session.add(models.Department(id=dept, code=f"CTRL-{dept.hex[:12]}", name="Synthetic test"))
        session.flush()
        session.add(
            models.User(
                id=user,
                email=f"{user}@example.invalid",
                display_name="Synthetic test",
                password_hash="not-a-login-hash",
                department_id=dept,
            )
        )
        session.flush()
        role = session.scalar(select(models.Role).where(models.Role.code == "admin"))
        session.add(models.UserRole(user_id=user, role_id=role.id))
        session.add(
            models.DatasetGenerationRun(
                id=dataset,
                name=f"controls-{dataset}",
                version=1,
                seed=1,
                generator_version="test",
                schema_version="0005",
                config_hash="a" * 64,
                config={},
                reporting_start=date(2025, 1, 1),
                reporting_end=date(2025, 1, 31),
            )
        )
        session.flush()
        session.add(
            models.Vendor(
                id=vendor,
                dataset_id=dataset,
                source_record_id="v1",
                vendor_number="V1",
                name="Synthetic",
                onboarded_at=datetime(2025, 1, 1, tzinfo=UTC),
                status="active",
            )
        )
        session.flush()
        session.add(
            models.Invoice(
                id=invoice,
                dataset_id=dataset,
                source_record_id="i1",
                vendor_id=vendor,
                department_id=dept,
                invoice_number="I1",
                invoice_date=date(2025, 1, 2),
                due_date=date(2025, 2, 2),
                currency="USD",
                net_amount="100.1234",
                tax_amount="0",
                freight_amount="0",
                gross_amount="100.1234",
                status="posted",
            )
        )
        session.flush()
        row = session.get(models.DatasetGenerationRun, dataset)
        row.status, row.record_count, row.output_checksum, row.completed_at = (
            "ready",
            1,
            "b" * 64,
            datetime.now(UTC),
        )
    scope = Scope(date(2025, 1, 1), date(2025, 1, 31), datetime(2025, 1, 31, 23, 59, tzinfo=UTC))
    with factory() as session:
        first = enqueue(session, actor, dataset, scope, ["RC-003"], {})
    with factory() as session:
        second = enqueue(session, actor, dataset, scope, ["RC-003"], {})
    assert first == second
    assert worker_once(factory)["status"] == "succeeded"
    assert worker_once(factory) is None
    with factory() as session:
        items = session.scalars(
            select(models.ControlViolation).where(models.ControlViolation.dataset_id == dataset)
        ).all()
        assert len(items) == 1 and items[0].invoice_id == invoice
        run = session.get(models.ControlExecutionRun, items[0].run_id)
        assert run.summary["exposure"]["by_currency"] == {"USD": "100.1234"}
        assert run.summary["records_processed"] == 1
    # Runtime append-only permissions and new schema rollback are checked on this disposable DB.
    runtime = create_engine(
        Settings().database_url().set(database=engine.url.database), hide_parameters=True
    )
    try:
        with runtime.begin() as conn:
            with pytest.raises(DBAPIError):
                with conn.begin_nested():
                    conn.execute(text("DELETE FROM control_exception_reviews"))
    finally:
        runtime.dispose()
    migrate(engine, "0004", downgrade=True)
    migrate(engine, "head")


@pytest.mark.skipif(
    os.getenv("RUN_GENERATOR_DB_TESTS") != "1", reason="Generated dataset loading opt-in required"
)
def test_all_rules_survive_ingestion_and_publication(disposable_database, monkeypatch, tmp_path):  # noqa: F811
    """Compare generated facts with their persisted equivalents across the entire queue."""
    from uuid import UUID

    from app.modules.risk.controls.engine import Snapshot, execute, exposure
    from app.modules.risk.controls.registry import REGISTRY
    from data_generation.config import Config
    from data_generation.database import load
    from data_generation.engine import generate
    from data_generation.output import write_dataset

    migrate(disposable_database, "head")
    name = disposable_database.url.database
    assert name.startswith("risklens_test_")
    monkeypatch.setenv("DB_NAME", name)
    settings = Settings()
    assert settings.database_url().database == name
    config = Config(transactions=160, employees=12, vendors=32, departments=2, anomaly_rate=0.5)
    data = generate(config)
    load(data, write_dataset(data, tmp_path / "snapshot", "csv"), batch_size=75)
    scope = Scope(config.start, config.end, datetime(2025, 12, 31, 23, 59, tzinfo=UTC))
    codes = sorted(REGISTRY)
    assert codes == [f"RC-{i:03}" for i in range(1, 21)]
    source = execute(Snapshot(data.tables, scope), codes)
    engine = create_engine(settings.database_url())
    factory = sessionmaker(engine, expire_on_commit=False)
    try:
        # The narrower projections must preserve evidence, excluded rows and
        # deduplicated financial exposure, including across department boundaries.
        with factory() as session:
            dept = str(data.tables["departments"][0]["id"])
            for window in (scope, Scope(scope.start, scope.end, scope.as_of, dept)):
                full = load_snapshot(session, UUID(data.id), window)
                for rule in codes:
                    projected = load_snapshot(session, UUID(data.id), window, code=rule)
                    expected = execute(full, [rule])[0]
                    actual = execute(projected, [rule])[0]
                    assert actual.records_processed == expected.records_processed, rule
                    assert actual.exceptions == expected.exceptions, rule
                    assert actual.not_evaluated == expected.not_evaluated, rule
                    assert exposure(projected, [actual]) == exposure(full, [expected]), rule
        with factory.begin() as session:
            user = models.User(
                email="qa@example.invalid", display_name="QA", password_hash="invalid"
            )
            session.add(user)
            session.flush()
            role = session.scalar(select(models.Role.id).where(models.Role.code == "admin"))
            session.add(models.UserRole(user_id=user.id, role_id=role))
        with factory() as session:
            runs = enqueue(session, Actor(user.id, "admin", None), UUID(data.id), scope, codes, {})
        published = [worker_once(factory) for _ in codes]
        assert {r["run_id"] for r in published if r["status"] == "succeeded"} == set(runs)
        assert worker_once(factory) is None
        with factory() as session:
            for expected, rid in zip(source, runs, strict=True):
                summary = session.get(models.ControlExecutionRun, UUID(rid)).summary
                assert summary["records_processed"] == expected.records_processed, expected.code
                assert summary["exception_count"] == len(expected.exceptions), expected.code
                assert len(summary["not_evaluated"]) == len(expected.not_evaluated), expected.code
                actual = session.scalars(
                    select(models.ControlViolation.result_key).where(
                        models.ControlViolation.run_id == UUID(rid)
                    )
                ).all()
                keys = {e["result_key"] for e in expected.exceptions}
                assert len(actual) == len(keys) and set(actual) == keys, expected.code
    finally:
        engine.dispose()
