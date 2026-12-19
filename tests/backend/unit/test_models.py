import importlib.util
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Numeric
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers

from app.core.database import SCHEMA_REVISION
from app.core.enums import AccessRole
from app.models import Base, Invoice, InvoiceItem
from app.modules.p2p.repository import InvoiceRepository


def test_all_models_and_relationships_configure() -> None:
    configure_mappers()
    assert len(Base.metadata.tables) == 64
    assert sum(len(table.foreign_key_constraints) for table in Base.metadata.tables.values()) == 176


def test_financial_columns_use_decimal_storage() -> None:
    for column in (Invoice.__table__.c.gross_amount, InvoiceItem.__table__.c.unit_price):
        assert isinstance(column.type, Numeric)
        assert column.type.asdecimal
        assert column.type.precision == 20
    assert Invoice.__table__.c.gross_amount.type.scale == 4
    assert InvoiceItem.__table__.c.unit_price.type.scale == 6


def test_business_duplicates_are_not_ingestion_duplicates() -> None:
    keys = {
        tuple(c.name for c in constraint.columns)
        for constraint in Invoice.__table__.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    }
    assert ("dataset_id", "source_record_id") in keys
    assert not any("invoice_number" in key for key in keys)


def test_every_foreign_key_has_a_covering_index() -> None:
    for table in Base.metadata.tables.values():
        prefixes = [tuple(c.name for c in index.columns) for index in table.indexes]
        for foreign_key in table.foreign_key_constraints:
            keys = tuple(c.name for c in foreign_key.columns)
            assert any(prefix[: len(keys)] == keys for prefix in prefixes), (table.name, keys)


def test_readiness_revision_matches_migration_head() -> None:
    root = Path(__file__).parents[3]
    script = ScriptDirectory.from_config(Config(str(root / "alembic.ini")))
    assert script.get_heads() == [SCHEMA_REVISION]


def test_schema_migration_is_frozen_and_compilable() -> None:
    root = Path(__file__).parents[3]
    spec = importlib.util.spec_from_file_location(
        "schema_migration", root / "backend/alembic/versions/0002_enterprise_schema.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert len([sql for sql in module.DDL if sql.startswith("CREATE TABLE ")]) == 40
    for table in Base.metadata.sorted_tables:
        from sqlalchemy.schema import CreateTable

        assert "CREATE TABLE" in str(CreateTable(table).compile(dialect=postgresql.dialect()))


def test_roles_match_the_four_role_contract() -> None:
    assert {role.value for role in AccessRole} == {"admin", "analyst", "auditor", "viewer"}


def test_invoice_repository_scopes_lookup_and_uses_bound_parameters() -> None:
    session = MagicMock()
    dataset_id, invoice_id = uuid4(), uuid4()
    InvoiceRepository(session, dataset_id).get(invoice_id)
    statement = session.scalar.call_args.args[0].compile(dialect=postgresql.dialect())
    assert set(statement.params.values()) == {dataset_id, invoice_id}
    assert str(dataset_id) not in str(statement)


def test_invoice_repository_rejects_unbounded_pagination() -> None:
    session = MagicMock()
    repository = InvoiceRepository(session, uuid4())
    with pytest.raises(ValueError):
        repository.list(limit=201)
    with pytest.raises(ValueError):
        repository.list(offset=-1)
    session.scalars.assert_not_called()
