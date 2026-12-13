"""Disposable PostgreSQL gate: source alone never proves transactional integrity."""

import os
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import sessionmaker

from app import models
from app.modules.risk.controls.access import Actor
from app.modules.risk.erm import service
from app.modules.risk.erm.domain import Policy
from tests.backend.integration.test_migrations import disposable_database, migrate  # noqa: F401

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MIGRATION_TESTS") != "1", reason="Disposable PostgreSQL required"
    ),
]


def test_risk_history_decimal_workflow_and_migration_rollback(disposable_database):  # noqa: F811
    engine = disposable_database
    migrate(engine, "head")
    factory = sessionmaker(engine, expire_on_commit=False)
    did, dept, owner_id, reviewer_id, pid = [uuid4() for _ in range(5)]
    owner, reviewer = Actor(owner_id, "analyst", dept), Actor(reviewer_id, "auditor", dept)
    with factory.begin() as session:
        session.add(models.Department(id=dept, code=str(dept), name="Synthetic"))
        session.flush()
        for uid in (owner_id, reviewer_id):
            session.add(
                models.User(
                    id=uid,
                    department_id=dept,
                    email=f"{uid}@example.invalid",
                    display_name="Synthetic",
                    password_hash="not-a-login-hash",
                )
            )
        session.flush()
        session.add(
            models.DatasetGenerationRun(
                id=did,
                name=f"erm-{did}",
                version=1,
                seed=0,
                generator_version="test",
                schema_version="0008",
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
        session.add(
            models.RiskPolicy(
                id=pid, version=1, created_by_id=owner_id, configuration=Policy().document()
            )
        )
    data = dict(
        dataset_id=did,
        department_id=dept,
        code="RISK-001",
        title="Synthetic duplicate settlement risk",
        description="Illustrative obligation",
        category="financial",
        business_process="procure_to_pay",
        owner_id=owner_id,
        root_cause="Insufficient review",
        mitigation_strategy="Dual independent review",
        review_date=date(2099, 1, 1),
        policy_id=pid,
        appetite_limit=None,
    )
    with factory() as session:
        risk = service.create(session, owner, data, "Identify risk", uuid4())
        rid = risk.id
        service.link_evidence(
            session,
            owner,
            risk,
            dict(
                kind="note",
                description="Original synthetic assessment evidence",
                violation_id=None,
                evidence_id=None,
                anomaly_run_id=None,
                invoice_id=None,
            ),
            uuid4(),
        )
        row = service.assess(
            session,
            owner,
            risk,
            dict(
                likelihood=2,
                financial_impact=2,
                operational_impact=1,
                effectiveness="0",
                exposure_amount="1234567890123456.1234",
                currency="USD",
            ),
            "Illustrative estimate",
            uuid4(),
        )
        aid = row.id
        service.act(session, reviewer, risk, "review", "Review evidence", uuid4())
        service.act(session, reviewer, risk, "accept", "Within illustrative appetite", uuid4())
        service.act(session, reviewer, risk, "close", "Treatment evidenced and reviewed", uuid4())
    with factory() as session:
        assert session.get(models.RiskRegister, rid).status == "closed"
        row = session.get(models.RiskAssessment, aid)
        assert row.exposure_amount == Decimal("1234567890123456.1234")
        assert row.residual_score == Decimal("4.0000")
        actions = list(
            session.scalars(
                select(models.RiskChangeEvent.action)
                .where(models.RiskChangeEvent.risk_id == rid)
                .order_by(models.RiskChangeEvent.version)
            )
        )
        assert actions == ["create", "link_evidence", "assess", "review", "accept", "close"]
    with engine.connect() as connection:
        for table in (
            "risk_policies",
            "risk_change_events",
            "risk_evidence_links",
            "risk_assessments",
            "risk_control_mappings",
        ):
            assert not connection.scalar(
                text("SELECT has_table_privilege('risklens_app', :table, 'UPDATE')"),
                {"table": table},
            )
            assert not connection.scalar(
                text("SELECT has_table_privilege('risklens_app', :table, 'DELETE')"),
                {"table": table},
            )
    migrate(engine, "0007", downgrade=True)
    assert "risk_policies" not in inspect(engine).get_table_names()
    assert "risk_register" in inspect(engine).get_table_names()
    migrate(engine, "head")
    with factory() as session:
        legacy = session.get(models.RiskRegister, rid)
        assert (
            legacy.title == data["title"] and legacy.policy_id is None and legacy.assessment_stale
        )
        assert session.get(models.RiskAssessment, aid).details is None
