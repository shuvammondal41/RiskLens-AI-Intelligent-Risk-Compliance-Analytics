import os
from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import DatasetGenerationRun, Department, Employee, Invoice, User, Vendor


@pytest.fixture
def db_session() -> Iterator[Session]:
    if os.getenv("RUN_DB_TESTS") != "1":
        pytest.skip("RUN_DB_TESTS=1 requires real migrated PostgreSQL/pgvector")
    engine = create_engine(Settings().database_url(), hide_parameters=True)
    try:
        with engine.connect() as connection:
            outer = connection.begin()
            try:
                with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
                    yield session
            finally:
                outer.rollback()
    finally:
        engine.dispose()


@pytest.fixture
def source_graph(db_session: Session) -> dict:
    suffix = uuid4().hex
    department = Department(code=suffix, name="Test department")
    db_session.add(department)
    db_session.flush()
    user = User(
        department_id=department.id,
        email=f"{suffix}@example.test",
        display_name="Synthetic test actor",
        password_hash="test-hash-not-a-credential",
    )
    db_session.add(user)
    db_session.flush()
    dataset = DatasetGenerationRun(
        name=suffix,
        version=1,
        seed=42,
        generator_version="test",
        schema_version="0003",
        config_hash="a" * 64,
        reporting_start=date(2026, 1, 1),
        reporting_end=date(2026, 12, 31),
        created_by_id=user.id,
    )
    db_session.add(dataset)
    db_session.flush()
    employee = Employee(
        dataset_id=dataset.id,
        source_record_id="employee-1",
        employee_number="E1",
        department_id=department.id,
        name="Synthetic requester",
        approval_limit=Decimal("500.0000"),
        currency="USD",
    )
    vendor = Vendor(
        dataset_id=dataset.id,
        source_record_id="vendor-1",
        vendor_number="V1",
        name="Synthetic vendor",
        onboarded_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    db_session.add_all([employee, vendor])
    db_session.flush()
    invoice = Invoice(
        dataset_id=dataset.id,
        source_record_id="invoice-1",
        vendor_id=vendor.id,
        submitted_by_id=employee.id,
        department_id=department.id,
        invoice_number="DUPLICATE-IS-ALLOWED",
        invoice_date=date(2026, 1, 2),
        due_date=date(2026, 2, 2),
        currency="USD",
        net_amount=Decimal("100.1234"),
        gross_amount=Decimal("100.1234"),
    )
    db_session.add(invoice)
    db_session.flush()
    return dict(
        dataset=dataset,
        department=department,
        user=user,
        employee=employee,
        vendor=vendor,
        invoice=invoice,
    )
