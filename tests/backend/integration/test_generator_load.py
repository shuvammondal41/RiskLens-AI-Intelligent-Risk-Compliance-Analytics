import os
from uuid import UUID

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from app.models import DatasetGenerationRun
from data_generation.config import Config
from data_generation.database import load, reset
from data_generation.engine import generate
from data_generation.validation import validate

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_GENERATOR_DB_TESTS") != "1",
        reason="Explicit synthetic load/reset test on disposable development DB",
    ),
]


def test_batch_load_counts_freeze_and_explicit_reset() -> None:
    # The fixed uncommon seed produces a stable test dataset; never reset a preexisting row.
    config = Config(
        seed=908172, transactions=128, vendors=8, employees=12, departments=2, anomaly_rate=0.5
    )
    data = generate(config)
    assert validate(data)["valid"]
    engine = create_engine(Settings().database_url(), hide_parameters=True)
    try:
        with engine.connect() as connection:
            assert (
                connection.scalar(
                    select(DatasetGenerationRun.id).where(DatasetGenerationRun.id == UUID(data.id))
                )
                is None
            ), "Preexisting test dataset: refusing to reset it"
        result = load(data, {"operational_checksum": "a" * 64}, batch_size=13)
        try:
            assert result["status"] == "committed"
            assert result["row_counts"]["invoices"]["newly_inserted_rows"] == 128
            with engine.begin() as connection:
                connection.execute(
                    text("SELECT set_config('risklens.reset_dataset', :id, true)"), {"id": data.id}
                )
                with pytest.raises(DBAPIError):
                    with connection.begin_nested():
                        connection.execute(
                            text("UPDATE invoices SET gross_amount=0 WHERE dataset_id=:id"),
                            {"id": UUID(data.id)},
                        )
                connection.execute(
                    text(
                        "CREATE TEMP TABLE dataset_generation_runs (id uuid, status text) "
                        "ON COMMIT DROP"
                    )
                )
                connection.execute(
                    text("INSERT INTO pg_temp.dataset_generation_runs VALUES (:id, 'draft')"),
                    {"id": UUID(data.id)},
                )
                with pytest.raises(DBAPIError):
                    with connection.begin_nested():
                        connection.execute(
                            text("UPDATE public.invoices SET gross_amount=0 WHERE dataset_id=:id"),
                            {"id": UUID(data.id)},
                        )
        finally:
            result = reset(data.id, f"RESET {data.id}")
            assert result["status"] == "committed"
            assert result["deleted_rows"]["invoices"] == 128
        with engine.connect() as connection:
            assert (
                connection.scalar(
                    select(DatasetGenerationRun.id).where(DatasetGenerationRun.id == UUID(data.id))
                )
                is None
            )
    finally:
        engine.dispose()
