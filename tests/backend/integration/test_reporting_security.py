"""Real HTTP, signed sessions and records in an isolated migrated database."""

import csv
import os
from datetime import UTC, datetime
from decimal import Decimal
from io import BytesIO, StringIO
from uuid import uuid4
from zipfile import ZipFile

import pytest
from pypdf import PdfReader
from sqlalchemy import select, text

from app import models as m
from tests.backend.integration.test_authentication import auth_system, sign_in  # noqa: F401
from tests.backend.integration.test_migrations import disposable_database  # noqa: F401

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MIGRATION_TESTS") != "1", reason="Disposable PostgreSQL required"
    ),
]
EXPORT = "/api/v1/reports/exports/"


@pytest.fixture
def book(auth_system):  # noqa: F811
    client, factory, password, ids = auth_system
    today = datetime.now(UTC).date()
    with factory.begin() as session:
        dept = session.get(m.User, ids["analyst"]).department_id
        other = m.Department(code=uuid4().hex, name="Outside")
        ds = m.DatasetGenerationRun(
            name="QA financial population",
            version=1,
            seed=42,
            generator_version="test",
            schema_version="0015",
            config_hash="f" * 64,
            reporting_start=today,
            reporting_end=today,
        )
        session.add_all([other, ds])
        session.flush()
        vendor = m.Vendor(dataset_id=ds.id, source_record_id="qa", vendor_number="QA", name="Test")
        engagement = m.AuditEngagement(
            dataset_id=ds.id,
            department_id=dept,
            code="QA",
            title="QA review",
            scope="Payables",
            lead_id=ids["auditor"],
            period_start=today,
            period_end=today,
        )
        session.add_all([vendor, engagement])
        session.flush()
        for number, dep, amount, currency, status in [
            ("=1+2", dept, "0.1001", "USD", "posted"),
            ("B", dept, "0.2002", "USD", "posted"),
            ("C", dept, "9.9999", "EUR", "posted"),
            ("D", dept, "129", "USD", "void"),
            ("outside", other.id, "700", "USD", "posted"),
        ]:
            session.add(
                m.Invoice(
                    dataset_id=ds.id,
                    vendor_id=vendor.id,
                    department_id=dep,
                    source_record_id=number,
                    invoice_number=number,
                    invoice_date=today,
                    due_date=today,
                    gross_amount=Decimal(amount),
                    net_amount=Decimal(amount),
                    currency=currency,
                    status=status,
                )
            )
        for title, owner in [("Owned", ids["analyst"]), ("Private", ids["admin"])]:
            f = m.AuditFinding(
                dataset_id=ds.id,
                engagement_id=engagement.id,
                title=title,
                description=title,
                recommendation="Investigate",
                severity="high",
                created_by_id=ids["auditor"],
                owner_id=owner,
                due_date=today,
            )
            session.add(f)
            session.flush()
            session.add(
                m.RemediationAction(
                    dataset_id=ds.id,
                    finding_id=f.id,
                    assigned_to_id=owner,
                    description=title + " task",
                    due_date=today,
                )
            )
        session.flush()
        invoices = {i.invoice_number: i.id for i in session.scalars(select(m.Invoice))}
        for reference, numbers in (("department", ["B"]), ("shared", ["B", "outside"])):
            payment = m.Payment(
                dataset_id=ds.id,
                source_record_id=reference,
                payment_reference=reference,
                vendor_id=vendor.id,
                account_token="synthetic-private",
                amount=Decimal("0.10") * len(numbers),
                currency="USD",
            )
            session.add(payment)
            session.flush()
            for number in numbers:
                session.add(
                    m.PaymentAllocation(
                        dataset_id=ds.id,
                        payment_id=payment.id,
                        invoice_id=invoices[number],
                        source_record_id=reference + number,
                        amount=Decimal("0.10"),
                    )
                )
        definition = m.ControlDefinition(
            code="QA", version=1, name="QA", description="QA", severity="high"
        )
        session.add(definition)
        session.flush()
        now = datetime.now(UTC)
        control = m.ControlExecutionRun(
            dataset_id=ds.id,
            requested_by_id=ids["analyst"],
            control_definition_id=definition.id,
            status="succeeded",
            as_of=now,
            started_at=now,
            completed_at=now,
            idempotency_key="QA",
            parameters={"scope": {"department_id": str(dept)}},
            summary={
                "records_processed": 3,
                "exception_count": 1,
                "not_evaluated": [{"reason": "No evidence"}],
            },
        )
        session.add(control)
        session.flush()
        ds.status = "ready"
        ds.record_count = 5
        ds.output_checksum = "a" * 64
        ds.completed_at = now
    client.headers["Authorization"] = "Bearer " + sign_in(client, password)
    return client, factory, password, ds.id, f"/api/v1/reports/audits/{engagement.id}.pdf", today


def test_assigned_scope_reconciles_csv_dashboard_and_pdf(book):
    client, _, _, did, path, today = book
    params = {"dataset_id": did}
    response = client.get(EXPORT + "transactions.csv", params=params)
    assert response.status_code == 200 and response.headers["x-rows-returned"] == "4"
    rows = list(csv.DictReader(StringIO(response.content.decode("utf-8-sig"))))
    assert {r["invoice_number"] for r in rows} == {"'=1+2", "B", "C", "D"}
    assert sum(
        Decimal(r["gross_amount"])
        for r in rows
        if r["status"] == "posted" and r["currency"] == "USD"
    ) == Decimal("0.3003")
    dashboard = client.get(
        "/api/v1/reports/executive", params={**params, "start": today, "end": today}
    )
    assert dashboard.status_code == 200
    data = dashboard.json()
    assert data["metrics"]["total_transaction_value"] == {"USD": "0.3003", "EUR": "9.9999"}
    assert data["control_effectiveness"] == {"passed": 1, "failed": 1}
    assert [row["title"] for row in data["recent_findings"]] == ["Owned"]
    pdf = client.get(path)
    assert pdf.status_code == 200 and pdf.headers["cache-control"] == "no-store"
    body = " ".join(page.extract_text() for page in PdfReader(BytesIO(pdf.content)).pages)
    assert "Private" not in body and "Owned task" in body
    body = " ".join(body.split())
    assert "USD 0.3003" in body and "EUR 9.9999" in body, body[:380]
    for kind in ("audit_findings", "remediation_actions"):
        response = client.get(EXPORT + kind + ".csv", params=params)
        assert (
            response.status_code == 200
            and "Owned" in response.text
            and "Private" not in response.text
        )


def test_export_denials_do_not_disclose_records_or_break_audit_fk(book):
    client, factory, password, did, path, _ = book
    unknown = uuid4()
    response = client.get(EXPORT + "transactions.csv", params={"dataset_id": unknown})
    assert response.status_code == 404
    assert (
        client.get(
            EXPORT + "transactions.csv", params={"dataset_id": did, "offset": -1}
        ).status_code
        == 422
    )
    assert client.get(EXPORT + "x" * 160 + ".csv", params={"dataset_id": did}).status_code == 422
    for role, code in (("auditor", 404), ("viewer", 403)):
        client.headers["Authorization"] = "Bearer " + sign_in(client, password, role)
        assert client.get(path).status_code == code
        response = client.get(EXPORT + "audit_findings.xlsx", params={"dataset_id": did})
        if role == "viewer":
            assert response.status_code == 403 and "content-disposition" not in response.headers
        else:
            assert response.status_code == 200 and response.headers["x-rows-returned"] == "0"
            with ZipFile(BytesIO(response.content)) as z:
                assert z.testzip() is None and b"Owned" not in z.read("xl/worksheets/sheet1.xml")
    with factory() as session:
        events = session.scalars(select(m.AuditLog).where(m.AuditLog.outcome == "denied")).all()
        assert any(e.object_id == unknown and e.dataset_id is None for e in events)
        assert any(
            e.action == "access.denied" and str(e.request_id) == response.headers["x-request-id"]
            for e in events
        )


def test_detail_cannot_disclose_company_wide_run_evidence(book):
    client, factory, _, did, _, today = book
    with factory.begin() as session:
        invoice = session.scalar(select(m.Invoice).where(m.Invoice.invoice_number == "B"))
        run = session.scalar(select(m.ControlExecutionRun))
        global_run = m.ControlExecutionRun(
            dataset_id=did,
            requested_by_id=run.requested_by_id,
            control_definition_id=run.control_definition_id,
            status="succeeded",
            as_of=run.as_of,
            idempotency_key="global",
            parameters={"scope": {"department_id": None}},
        )
        session.add(global_run)
        session.flush()
        for item, label in [(global_run, "restricted"), (run, "department")]:
            session.add(
                m.ControlViolation(
                    dataset_id=did,
                    run_id=item.id,
                    invoice_id=invoice.id,
                    result_key=label,
                    severity="high",
                    description=label,
                    evidence={"type": label},
                )
            )
    response = client.get(f"/api/v1/transactions/{invoice.id}", params={"dataset_id": did})
    assert response.status_code == 200
    assert [r["evidence"]["type"] for r in response.json()["risk_flags"]] == ["department"]
    dashboard = client.get(
        "/api/v1/reports/executive", params={"dataset_id": did, "start": today, "end": today}
    )
    assert dashboard.json()["exposure_trend"] == [
        {"month": today.strftime("%Y-%m"), "currency": "USD", "value": "0.2002"}
    ]


def test_reporting_role_cannot_read_base_tables_or_modify_views(db_session):
    for table in m.Base.metadata.tables:
        assert not db_session.scalar(
            text("SELECT has_table_privilege('risklens_reader',:name,'SELECT')"), {"name": table}
        )
    views = db_session.scalars(
        text("SELECT viewname FROM pg_views WHERE schemaname='public' AND viewname LIKE 'bi_%'")
    ).all()
    assert len(views) == 5
    for view in views:
        assert db_session.scalar(
            text("SELECT has_table_privilege('risklens_reader',:name,'SELECT')"), {"name": view}
        )
        assert not db_session.scalar(
            text("SELECT has_table_privilege('risklens_app',:name,'INSERT, UPDATE, DELETE')"),
            {"name": view},
        )
    assert not db_session.scalar(
        text("SELECT has_table_privilege('risklens_app','alembic_version','UPDATE')")
    )


def test_analyst_export_projections_return_the_expected_grain(book):
    from xml.etree import ElementTree

    client, _, _, did, _, _ = book
    for kind, count in {
        "transactions": 4,
        "control_results": 1,
        "control_violations": 0,
        "risks": 0,
        "audit_findings": 1,
        "remediation_actions": 1,
        "data_quality": 0,
        "model_evaluations": 0,
    }.items():
        response = client.get(EXPORT + kind + ".xlsx", params={"dataset_id": did})
        assert response.status_code == 200, kind
        assert int(response.headers["x-rows-returned"]) == count
        with ZipFile(BytesIO(response.content)) as archive:
            assert archive.testzip() is None
            sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
            rows = sheet.findall(".//{*}row")
            assert len(rows) == count + 1
            assert all(len(row) == len(rows[0]) for row in rows)
            assert not sheet.findall(".//{*}f")


def test_task_assignment_does_not_grant_sibling_task_access(book):
    client, factory, _, did, path, today = book
    with factory.begin() as session:
        analyst = session.scalar(
            select(m.AuditFinding.owner_id).where(m.AuditFinding.title == "Owned")
        )
        fid = session.scalar(select(m.AuditFinding.id).where(m.AuditFinding.title == "Private"))
        session.add(
            m.RemediationAction(
                dataset_id=did,
                finding_id=fid,
                assigned_to_id=analyst,
                description="Shared follow-up",
                due_date=today,
            )
        )
    tasks = client.get(f"/api/v1/audits/findings/{fid}/tasks", params={"as_of": today})
    assert tasks.status_code == 200
    assert [t["description"] for t in tasks.json()] == ["Shared follow-up"]
    listing = client.get("/api/v1/audits/remediation", params={"as_of": today, "dataset_id": did})
    assert {t["description"] for t in listing.json()} == {"Shared follow-up", "Owned task"}
    export = client.get(EXPORT + "remediation_actions.csv", params={"dataset_id": did})
    assert "Shared follow-up" in export.text and "Private task" not in export.text
    pdf = client.get(path)
    body = " ".join(page.extract_text() for page in PdfReader(BytesIO(pdf.content)).pages)
    assert "Shared follow-up" in body and "Private task" not in body


def test_mixed_department_payment_is_only_visible_in_organization_scope(book):
    client, factory, password, did, _, _ = book
    with factory() as session:
        invoices = {i.invoice_number: i.id for i in session.scalars(select(m.Invoice))}
    params = {"dataset_id": did}
    path = f"/api/v1/transactions/{invoices['B']}"
    outside = f"/api/v1/transactions/{invoices['outside']}"
    assert client.get(outside, params=params).status_code == 404
    assert client.get(path, params={"dataset_id": uuid4()}).status_code == 404
    response = client.get(path, params=params)
    assert [p["reference"] for p in response.json()["payments"]] == ["department"]
    client.headers["Authorization"] = "Bearer " + sign_in(client, password, "admin")
    response = client.get(path, params=params)
    assert {p["reference"] for p in response.json()["payments"]} == {"shared", "department"}
    assert "synthetic-private" not in response.text


def test_models_and_export_require_consistent_department_attribution(book):
    """A valid single-department feature schema cannot override a conflicting enrollment."""
    client, factory, password, did, _, _ = book
    with factory.begin() as session:
        invoice = session.scalar(select(m.Invoice).where(m.Invoice.invoice_number == "B"))
        other = session.scalar(select(m.Department.id).where(m.Department.name == "Outside"))
        dept = invoice.department_id
        user = session.scalar(select(m.User.id).where(m.User.department_id == dept))
        registry = m.ModelRegistry(name="Synthetic QA", description="Scope test")
        session.add(registry)
        session.flush()
        versions = []
        for number, (training, enrolled) in enumerate(
            [([dept], dept), ([other], other), ([dept, other], dept), ([dept], other)], 1
        ):
            item = m.ModelVersion(
                model_id=registry.id,
                version=number,
                training_dataset_id=did,
                submitted_by_id=user,
                artifact_key="inert",
                artifact_checksum="a" * 64,
                feature_schema={"department_ids": list(map(str, training))},
            )
            session.add(item)
            session.flush()
            versions.append(str(item.id))
            session.add(
                m.ModelGovernance(
                    model_version_id=item.id,
                    owner_id=user,
                    department_id=enrolled,
                    revision=1,
                    state="experimental",
                    card={},
                    policy={},
                )
            )
            session.add(
                m.ModelEvaluation(
                    model_version_id=item.id,
                    dataset_id=did,
                    split_checksum="b" * 64,
                    evaluated_by_id=user,
                    evaluated_at=datetime.now(UTC),
                    status="warning",
                    metrics={"model": {"test": {"precision": number / 10}}},
                )
            )

    def download():
        response = client.get(EXPORT + "model_evaluations.csv", params={"dataset_id": did})
        assert response.status_code == 200
        return list(csv.DictReader(StringIO(response.content.decode("utf-8-sig"))))

    assert [r["model_version_id"] for r in download()] == versions[:1]
    api = "/api/v1/model-governance"
    assert [r["version_id"] for r in client.get(api + "/models").json()["items"]] == versions[:1]
    listing = client.get(f"{api}/models/{registry.id}/versions")
    assert [v["id"] for v in listing.json()["items"]] == versions[:1]
    for index, vid in enumerate(versions):
        response = client.get(f"{api}/versions/{vid}/evaluations")
        assert response.status_code == (200 if index == 0 else 404)
    client.headers["Authorization"] = "Bearer " + sign_in(client, password, "admin")
    assert {r["model_version_id"] for r in download()} == set(versions)


def test_dashboard_does_not_confirm_out_of_scope_ready_snapshot(book):
    client, factory, _, did, _, today = book
    with factory.begin() as session:
        hidden = m.DatasetGenerationRun(
            name="Outside scope",
            version=1,
            seed=12,
            generator_version="test",
            schema_version="0015",
            config_hash="c" * 64,
            reporting_start=today,
            reporting_end=today,
        )
        session.add(hidden)
        session.flush()
        hidden.status = "ready"
        hidden.record_count = 0
        hidden.output_checksum = "e" * 64
        hidden.completed_at = datetime.now(UTC)
    datasets = client.get("/api/v1/reports/datasets").json()
    assert [d["id"] for d in datasets] == [str(did)]
    for unknown in (hidden.id, uuid4()):
        report = client.get(
            "/api/v1/reports/executive",
            params={"dataset_id": unknown, "start": today, "end": today},
        )
        assert report.status_code == 404


def test_viewer_risk_summary_is_independent_of_private_control_records(book):
    client, factory, password, did, _, today = book
    with factory.begin() as session:
        control = session.scalar(select(m.ControlExecutionRun))
        user = session.get(m.User, control.requested_by_id)
        session.add(
            m.RiskRegister(
                dataset_id=did,
                department_id=user.department_id,
                owner_id=user.id,
                code="QA-1",
                title="Risk",
                description="Synthetic policy",
                category="QA",
            )
        )
        control.summary = {"records_processed": 1, "exception_count": 2}

    params = {"dataset_id": did, "start": today, "end": today}
    path = "/api/v1/reports/executive"
    assert client.get(path, params=params).status_code == 409
    client.headers["Authorization"] = "Bearer " + sign_in(client, password, "viewer")
    result = client.get(path, params=params)
    assert result.status_code == 200
    data = result.json()
    assert data["risk_categories"] == {"QA": 1}
    assert data["heatmap"]["legacy_without_history"] == 1
    assert data["control_effectiveness"] is None and not data["recent_findings"]
    assert data["metrics"]["total_transaction_value"] is None


def test_transactions_paginate_equal_dates_and_treat_search_as_literal(book):
    client, _, _, did, _, _ = book

    def page(**params):
        response = client.get("/api/v1/transactions", params={"dataset_id": did, **params})
        assert response.status_code == 200
        return response.json()

    first = page(limit=2)
    second = page(limit=2, offset=2)
    assert len(first) == len(second) == 2
    assert first + second == page() and len({r["id"] for r in first + second}) == 4
    assert [r["invoice_number"] for r in page(search="b", status="posted")] == ["B"]
    assert page(search="b", status="void") == []
    assert page(search="%") == [] and page(search="_") == []


def test_risk_search_respects_literal_wildcard_characters(book):
    client, factory, _, did, _, _ = book
    with factory.begin() as session:
        user = session.get(m.User, session.scalar(select(m.ControlExecutionRun.requested_by_id)))
        for title, code in [("10% tolerance", "QA_A"), ("10x tolerance", "QA-B")]:
            session.add(
                m.RiskRegister(
                    dataset_id=did,
                    department_id=user.department_id,
                    owner_id=user.id,
                    code=code,
                    title=title,
                    description="Synthetic policy",
                )
            )
    for search in ("10%", "qa_"):
        rows = client.get("/api/v1/risks", params={"dataset_id": did, "search": search})
        assert rows.status_code == 200 and [row["code"] for row in rows.json()] == ["QA_A"]


def test_no_control_coverage_never_reports_zero_exposure(book):
    client, factory, _, did, _, today = book
    with factory.begin() as session:
        run = session.scalar(select(m.ControlExecutionRun))
        run.summary = {
            "records_processed": 1,
            "exception_count": 0,
            "not_evaluated": [{"reason": "missing history"}],
        }
    report = client.get(
        "/api/v1/reports/executive", params={"dataset_id": did, "start": today, "end": today}
    )
    assert report.status_code == 200
    data = report.json()
    for key in (
        "flagged_transactions",
        "high_risk_transactions",
        "estimated_financial_exposure",
        "control_pass_rate",
    ):
        assert data["metrics"][key] is None
    assert data["control_effectiveness"] is None


def test_latest_rule_version_replaces_prior_coverage_and_alerts(book):
    client, factory, _, did, _, today = book
    with factory.begin() as session:
        old = session.scalar(select(m.ControlExecutionRun))
        definition = m.ControlDefinition(
            code="QA", version=2, name="revised", description="QA", severity="high"
        )
        session.add(definition)
        session.flush()
        session.add(
            m.ControlViolation(
                dataset_id=did,
                run_id=old.id,
                invoice_id=session.scalar(
                    select(m.Invoice.id).where(m.Invoice.invoice_number == "B")
                ),
                result_key="old",
                severity="high",
                description="superseded",
                evidence={"type": "old"},
            )
        )
        session.add(
            m.ControlExecutionRun(
                dataset_id=did,
                requested_by_id=old.requested_by_id,
                control_definition_id=definition.id,
                status="succeeded",
                as_of=old.as_of,
                started_at=old.started_at,
                completed_at=datetime.now(UTC),
                idempotency_key="second",
                parameters=old.parameters,
                summary={"records_processed": 3, "exception_count": 0, "not_evaluated": []},
            )
        )
    report = client.get(
        "/api/v1/reports/executive", params={"dataset_id": did, "start": today, "end": today}
    )
    assert report.status_code == 200
    data = report.json()
    assert data["control_effectiveness"] == {"passed": 3, "failed": 0}
    assert data["metrics"]["flagged_transactions"] == 0


def test_transaction_paging_keeps_scope_sort_and_search_before_offset(book):
    client, _, _, did, _, _ = book

    def page(**params):
        response = client.get(
            "/api/v1/transactions", params={"dataset_id": did, "status": "posted", **params}
        )
        assert response.status_code == 200
        return response.json()

    all_rows = page()
    assert {r["invoice_number"] for r in all_rows} == {"B", "C", "=1+2"}
    assert page(limit=1, offset=1) == all_rows[1:2]
    assert [r["invoice_number"] for r in page(limit=1, search="B")] == ["B"]
    assert page(search="outside") == [] and page(search="%") == []


def test_scoped_count_and_indicator_access(book):
    client, _, password, did, _, today = book
    page = client.get(
        "/api/v1/transactions",
        params=dict(dataset_id=did, envelope=True, status="posted", offset=5, limit=1),
    ).json()
    assert page == dict(items=[], total=3, limit=1, offset=5)
    params = dict(dataset_id=did, start=today, end=today, currency="USD")
    path = "/api/v1/reports/indicators"
    values = client.get(path, params=params).json()["items"]
    assert len(values) == 15 and values[0]["population"] == 2 and values[1]["value"] is None
    assert client.get(path, params=params | dict(currency="xx")).status_code == 422
    assert client.get(path, params=params | dict(department_id=uuid4())).status_code == 403
    client.headers["Authorization"] = "Bearer " + sign_in(client, password, "viewer")
    assert client.get(path, params=params).status_code == 403


def test_snapshot_replay_scope_revocation_and_content(book):
    from hashlib import sha256

    client, factory, password, did, path, _ = book
    endpoint = "/api/v1/reports"
    headers = {"Idempotency-Key": uuid4().hex}
    req = dict(kind="audit", dataset_id=str(did), engagement_id=path.split("/")[-1][:-4])
    started = client.post(endpoint, json=req, headers=headers)
    assert started.status_code == 202, started.text
    url = started.json()["status_url"]
    replay = client.post(endpoint, json=req, headers=headers).json()
    assert replay["status_url"] == url and replay["status"] == "ready"
    data = client.get(url + "/download")
    assert data.status_code == 200 and data.headers["cache-control"] == "no-store"
    assert sha256(data.content).hexdigest() == client.get(url).json()["sha256"]
    assert "Owned task" in data.text and "Private" not in data.text and "USD 0\\.3003" in data.text
    export = dict(kind="transactions", dataset_id=str(did))
    assert client.post(endpoint, json=export, headers=headers).status_code == 409
    csv_url = client.post(endpoint, json=export, headers={"Idempotency-Key": uuid4().hex}).json()[
        "status_url"
    ]
    assert "'=1+2" in client.get(csv_url + "/download").text
    with factory.begin() as session:
        owned = session.scalar(select(m.AuditFinding).where(m.AuditFinding.title == "Owned"))
        owned.title = "Updated criteria"
    assert client.get(url + "/download").status_code == 409
    client.headers["Authorization"] = "Bearer " + sign_in(client, password, "admin")
    assert client.get(url).status_code == client.get(url + "/download").status_code == 404
    client.headers["Authorization"] = "Bearer " + sign_in(client, password, "viewer")
    assert client.post(endpoint, json=req, headers=headers).status_code == 403
