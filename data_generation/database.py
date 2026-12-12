"""CLI-only PostgreSQL operations. No scientific labels are inserted into application tables."""

from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID, uuid4

from data_generation import SCHEMA_REVISION, VERSION
from data_generation.engine import TABLE_ORDER, Dataset


def load(data: Dataset, export: dict, *, batch_size: int = 5000) -> dict:
    if not 1 <= batch_size <= 50_000:
        raise ValueError("Batch size must be 1..50000")
    from sqlalchemy import MetaData, create_engine, func, insert, select, text
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    from app.core.config import Settings
    from app.core.database import SCHEMA_REVISION as DATABASE_REVISION

    started = perf_counter()
    engine = create_engine(
        Settings().database_url(), hide_parameters=True, connect_args={"connect_timeout": 5}
    )
    counts = {}
    try:
        with engine.begin() as connection:
            if (
                connection.scalar(text("SELECT version_num FROM alembic_version"))
                != DATABASE_REVISION
            ):
                raise ValueError("Apply Alembic head before loading data")
            metadata = MetaData()
            metadata.reflect(
                connection, only=[*TABLE_ORDER, "dataset_generation_runs", "audit_logs"]
            )
            manifests = metadata.tables["dataset_generation_runs"]
            if connection.scalar(select(manifests.c.id).where(manifests.c.id == UUID(data.id))):
                raise ValueError(
                    "Dataset already exists; choose a new configuration or explicitly reset it"
                )
            connection.execute(
                insert(manifests),
                {
                    "id": UUID(data.id),
                    "name": f"synthetic-{data.id}",
                    "version": 1,
                    "seed": data.config.seed,
                    "generator_version": VERSION,
                    "schema_version": SCHEMA_REVISION,
                    "config_hash": data.config.config_hash(),
                    "reporting_start": data.config.start,
                    "reporting_end": data.config.end,
                    "status": "generating",
                    "config": data.config.payload()
                    | {"producer": "risklens-ai-synthetic", "department_budgets": data.budgets},
                },
            )
            for name in TABLE_ORDER:
                table = metadata.tables[name]
                rows = data.tables[name]
                # Reflection expects UUID objects; exports use strings.
                uuid_columns = {
                    column.name
                    for column in table.c
                    if column.type.__class__.__name__ in {"UUID", "Uuid"}
                }
                existing_count = 0
                if name == "departments":
                    existing = (
                        connection.execute(
                            select(table).where(table.c.id.in_([UUID(row["id"]) for row in rows]))
                        )
                        .mappings()
                        .all()
                    )
                    expected = {row["id"]: row for row in rows}
                    for row in existing:
                        if any(
                            row[key] != expected[str(row["id"])][key]
                            for key in ("code", "name", "is_active")
                        ):
                            raise ValueError(
                                "Existing department differs from generated reference data"
                            )
                    existing_count = len(existing)
                statement = (
                    pg_insert(table).on_conflict_do_nothing(index_elements=["id"])
                    if name == "departments"
                    else insert(table)
                )
                for offset in range(0, len(rows), batch_size):
                    batch = [
                        {
                            key: UUID(value) if key in uuid_columns and value is not None else value
                            for key, value in row.items()
                        }
                        for row in rows[offset : offset + batch_size]
                    ]
                    connection.execute(statement, batch)
                scope = (
                    table.c.id.in_([UUID(row["id"]) for row in rows])
                    if name == "departments"
                    else table.c.dataset_id == UUID(data.id)
                )
                actual = connection.scalar(select(func.count()).select_from(table).where(scope))
                if actual != len(rows):
                    raise ValueError(f"Database count mismatch for {name}")
                counts[name] = {
                    "verified_dataset_rows": actual,
                    "newly_inserted_rows": actual - existing_count,
                }
            connection.execute(
                manifests.update()
                .where(manifests.c.id == UUID(data.id))
                .values(
                    status="ready",
                    record_count=len(data.tables["invoices"]),
                    output_checksum=export["operational_checksum"],
                    completed_at=datetime.now(UTC),
                )
            )
            connection.execute(
                insert(metadata.tables["audit_logs"]),
                {
                    "id": uuid4(),
                    "actor_id": None,
                    "actor_role": None,
                    "dataset_id": None,
                    "action": "synthetic_dataset_loaded",
                    "object_type": "dataset",
                    "object_id": UUID(data.id),
                    "request_id": uuid4(),
                    "outcome": "success",
                    "safe_metadata": {"source_checksum": export["operational_checksum"]},
                },
            )
        # Report counts only after commit, not from submitted batch lengths or driver rowcount.
        return {
            "status": "committed",
            "load_seconds": perf_counter() - started,
            "row_counts": counts,
            "audit_rows_inserted": 1,
            "manifest_rows_inserted": 1,
            "newly_inserted_total": sum(row["newly_inserted_rows"] for row in counts.values()) + 2,
        }
    finally:
        engine.dispose()


def require_confirmation(dataset_id: str, confirmation: str | None) -> UUID:
    parsed = UUID(dataset_id)
    if confirmation != f"RESET {parsed}":
        raise ValueError(f"Reset requires --confirm 'RESET {parsed}'")
    return parsed


def reset(dataset_id: str, confirmation: str | None) -> dict:
    target = require_confirmation(
        dataset_id, confirmation
    )  # Before connecting or requesting owner credentials.
    from sqlalchemy import MetaData, create_engine, delete, insert, select, text

    from app.core.config import Settings
    from app.core.database import SCHEMA_REVISION as DATABASE_REVISION

    engine = create_engine(
        Settings().database_url(migration=True),
        hide_parameters=True,
        connect_args={"connect_timeout": 5},
    )
    try:
        with engine.begin() as connection:
            metadata = MetaData()
            metadata.reflect(
                connection, only=[*TABLE_ORDER, "dataset_generation_runs", "audit_logs"]
            )
            manifest = metadata.tables["dataset_generation_runs"]
            row = (
                connection.execute(
                    select(manifest).where(manifest.c.id == target).with_for_update()
                )
                .mappings()
                .one_or_none()
            )
            if row is None or row["config"].get("producer") != "risklens-ai-synthetic":
                raise ValueError(
                    "Reset accepts only an existing RiskLens synthetic generator dataset"
                )
            if (
                connection.scalar(text("SELECT version_num FROM alembic_version"))
                != DATABASE_REVISION
            ):
                raise ValueError("Apply Alembic head before resetting a dataset")
            connection.execute(
                text("SELECT set_config('risklens.reset_dataset', :id, true)"), {"id": str(target)}
            )
            removed = {}
            for name in reversed(TABLE_ORDER):
                if name == "departments":
                    continue  # Preserve organization-wide department references.
                table = metadata.tables[name]
                result = connection.execute(delete(table).where(table.c.dataset_id == target))
                removed[name] = result.rowcount
            connection.execute(delete(manifest).where(manifest.c.id == target))
            connection.execute(
                insert(metadata.tables["audit_logs"]),
                {
                    "id": uuid4(),
                    "actor_id": None,
                    "actor_role": None,
                    "dataset_id": None,
                    "action": "synthetic_dataset_reset",
                    "object_type": "dataset",
                    "object_id": target,
                    "request_id": uuid4(),
                    "outcome": "success",
                    "safe_metadata": {"department_references_retained": True},
                },
            )
        return {"status": "committed", "deleted_rows": removed, "departments_retained": True}
    finally:
        engine.dispose()
