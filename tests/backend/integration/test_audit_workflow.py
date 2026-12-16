"""Opt-in PostgreSQL control-to-closure gate; not a passing offline test."""

import os
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app import models
from app.modules.findings.workflow import service
from app.modules.findings.workflow.sample import generate
from app.modules.risk.controls.access import Actor
from app.modules.risk.controls.engine import Scope, execute
from app.modules.risk.controls.service import load_snapshot
from tests.backend.integration.test_migrations import disposable_database, migrate  # noqa: F401

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MIGRATION_TESTS") != "1", reason="Disposable PostgreSQL required"
    ),
]


def test_control_violation_finding_remediation_verified_closure_and_rollback_guard(  # noqa: F811
    disposable_database,  # noqa: F811
):  # noqa: F811
    engine = disposable_database
    migrate(engine, "head")
    migrate(engine, "0008", downgrade=True)
    migrate(engine, "head")
    factory = sessionmaker(engine, expire_on_commit=False)
    did, dept, author_id, reviewer_id, owner_id, definition_id, run_id, violation_id = [
        uuid4() for _ in range(8)
    ]
    author, reviewer, owner = (
        Actor(author_id, "auditor", dept),
        Actor(reviewer_id, "auditor", dept),
        Actor(owner_id, "analyst", dept),
    )
    sample = generate(42)["engagements"][0]["findings"][0]
    with factory.begin() as session:
        session.add(models.Department(id=dept, code=str(dept), name="Synthetic audit"))
        session.flush()
        roles = {str(r.code): r.id for r in session.scalars(select(models.Role))}
        for uid, role in [(author_id, "auditor"), (reviewer_id, "auditor"), (owner_id, "analyst")]:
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
            session.add(models.UserRole(user_id=uid, role_id=roles[role]))
        session.add(
            models.DatasetGenerationRun(
                id=did,
                name=f"audit-{did}",
                version=1,
                seed=42,
                generator_version="test",
                schema_version="0009",
                config_hash="a" * 64,
                config={},
                status="draft",
                reporting_start=date(2025, 1, 1),
                reporting_end=date(2025, 1, 31),
                output_checksum="b" * 64,
                record_count=2,
            )
        )
        session.flush()
        vendor_id = uuid4()
        session.add(
            models.Vendor(
                id=vendor_id,
                dataset_id=did,
                source_record_id="vendor",
                vendor_number="SYN-V1",
                name="Synthetic supplier",
                status="active",
            )
        )
        session.flush()
        for number in range(2):
            session.add(
                models.Invoice(
                    id=uuid4(),
                    dataset_id=did,
                    source_record_id=str(number),
                    vendor_id=vendor_id,
                    submitted_by_id=None,
                    purchase_order_id=None,
                    department_id=dept,
                    invoice_number="INV-DUP",
                    invoice_date=date(2025, 1, 10),
                    due_date=date(2025, 2, 10),
                    currency="USD",
                    net_amount="100.0000",
                    tax_amount="0",
                    freight_amount="0",
                    gross_amount="100.0000",
                    status="posted",
                )
            )
        session.flush()
        dataset = session.get(models.DatasetGenerationRun, did)
        dataset.status = "ready"
        dataset.completed_at = datetime.now(UTC)
        session.flush()
        detected = execute(
            load_snapshot(
                session,
                did,
                Scope(
                    date(2025, 1, 1),
                    date(2025, 1, 31),
                    datetime(2025, 1, 31, 23, 59, tzinfo=UTC),
                    str(dept),
                ),
            ),
            ["RC-001"],
        )[0]
        assert len(detected.exceptions) == 2
        detected_exception = detected.exceptions[0]
        session.add(
            models.ControlDefinition(
                id=definition_id,
                code="RC-001",
                version=1,
                name="Duplicate invoice",
                description="Synthetic control",
                parameters={},
                severity="high",
            )
        )
        session.flush()
        session.add(
            models.ControlExecutionRun(
                id=run_id,
                dataset_id=did,
                control_definition_id=definition_id,
                requested_by_id=owner_id,
                status="succeeded",
                as_of=datetime(2025, 1, 31, tzinfo=UTC),
                parameters={"scope": {"department_id": str(dept)}},
                idempotency_key=str(run_id),
                summary={},
            )
        )
        session.flush()
        session.add(
            models.ControlViolation(
                id=violation_id,
                dataset_id=did,
                run_id=run_id,
                result_key=detected_exception["result_key"],
                invoice_id=UUID(detected_exception["target_id"]),
                severity="high",
                description="Actual synthetic detector output",
                evidence=detected_exception,
            )
        )
    with factory() as session:
        eng = service.create_engagement(
            session,
            author,
            dict(
                dataset_id=did,
                department_id=dept,
                lead_id=author_id,
                code="SYN-AUD-1",
                title="Synthetic P2P audit",
                scope="Invoices",
                objectives="Test duplicate control",
                business_processes=["procure_to_pay"],
                period_start=date(2025, 1, 1),
                period_end=date(2025, 1, 31),
            ),
            "Original synthetic plan",
            uuid4(),
        )
        service.configure_engagement(
            session, author, eng, "assignment", "Assign independent reviewer", uuid4(), reviewer_id
        )
        service.configure_engagement(session, author, eng, "activate", "Begin work", uuid4())
        item = service.create_finding(
            session,
            author,
            eng,
            dict(
                title=sample["title"],
                description=sample["condition"],
                criteria=sample["criteria"],
                root_cause=sample["root_cause"],
                business_consequence=sample["business_consequence"],
                financial_exposure="100.0000",
                exposure_currency="USD",
                exposure_basis=sample["exposure_basis"],
                severity="high",
                recommendation=sample["recommendation"],
                owner_id=owner_id,
                due_date=date(2099, 1, 1),
                source_violation_id=violation_id,
            ),
            "Audit judgment on detected exception",
            uuid4(),
        )
        fid = item.id
        service.response(
            session, owner, eng, item, "Synthetic management accepts responsibility", uuid4()
        )
        service.act(session, author, eng, item, "submit", "Ready for independent review", uuid4())
        with pytest.raises(PermissionError):
            service.act(session, author, eng, item, "approve", "Cannot self approve", uuid4())
        service.act(
            session, reviewer, eng, item, "approve", "Criteria and evidence reviewed", uuid4()
        )
        task = service.create_task(
            session,
            owner,
            eng,
            item,
            dict(
                assigned_to_id=owner_id,
                description="Implement dual invoice review",
                due_date=date(2098, 12, 31),
            ),
            uuid4(),
        )
        service.act(session, owner, eng, item, "start_remediation", "Start approved work", uuid4())
        proof = service.upload(
            session,
            owner,
            eng,
            item,
            b"Synthetic implemented remediation evidence\n",
            "remediation.txt",
            "text/plain",
            "remediation",
            uuid4(),
        )
        service.task_progress(
            session, owner, eng, item, task, 100, "Completion with evidence", proof.id, uuid4()
        )
        service.act(session, owner, eng, item, "request_validation", "All tasks submitted", uuid4())
        with pytest.raises(ValueError):
            service.act(session, reviewer, eng, item, "close", "Cannot skip validation", uuid4())
        service.verify_task(
            session, reviewer, eng, item, task, True, "Independently reperform control", uuid4()
        )
        closure = service.upload(
            session,
            reviewer,
            eng,
            item,
            b"Synthetic independent closure verification\n",
            "validation.txt",
            "text/plain",
            "validation",
            uuid4(),
        )
        service.act(
            session, reviewer, eng, item, "close", "Evidence-based closure", uuid4(), closure.id
        )
    with factory() as session:
        item = session.get(models.AuditFinding, fid)
        assert item.status == "closed" and item.closure_evidence_id is not None
        events = list(
            session.scalars(
                select(models.AuditWorkflowEvent)
                .where(models.AuditWorkflowEvent.finding_id == fid)
                .order_by(models.AuditWorkflowEvent.version)
            )
        )
        assert [
            e.changes["after"]
            for e in events
            if e.action
            in {
                "finding_submit",
                "finding_approve",
                "finding_start_remediation",
                "finding_request_validation",
                "finding_close",
            }
        ] == ["under_review", "approved", "remediation_in_progress", "validation", "closed"]
        assert (
            session.scalar(
                select(models.EvidenceAttachment).where(
                    models.EvidenceAttachment.evidence_id == proof.id
                )
            ).content
            == b"Synthetic implemented remediation evidence\n"
        )
    with engine.connect() as connection:
        for table in (
            "audit_workflow_events",
            "evidence_attachments",
            "evidence_records",
            "management_responses",
        ):
            assert not connection.scalar(
                text("SELECT has_table_privilege('risklens_app', :table, 'UPDATE')"),
                {"table": table},
            )
            assert not connection.scalar(
                text("SELECT has_table_privilege('risklens_app', :table, 'DELETE')"),
                {"table": table},
            )
    with pytest.raises(DBAPIError):
        migrate(engine, "0008", downgrade=True)
