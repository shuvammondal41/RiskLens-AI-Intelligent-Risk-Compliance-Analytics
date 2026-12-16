"""File integrity, spreadsheet safety and explicit route authorization."""

import csv
from io import BytesIO, StringIO
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from pypdf import PdfReader

from app.modules.identity.permissions import authorize_route
from app.modules.reporting.files import csv_bytes, pdf_bytes, xlsx_bytes


@pytest.mark.parametrize(
    "value",
    ["\ufeff=1", "\u200b+1", "＝1", "=1+1", " +SUM(A1:A2)", "@SUM(1)", "\t=2", '-HYPERLINK("x")'],
)
def test_formula_cells_are_text(value: str) -> None:
    document = csv_bytes(["value"], [[value]]).decode("utf-8-sig")
    assert list(csv.reader(StringIO(document)))[1][0] == "'" + value
    workbook = xlsx_bytes(["value"], [[value]])
    with ZipFile(BytesIO(workbook)) as archive:
        assert archive.testzip() is None
        root = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        assert root.find(".//x:row[@r='2']/x:c", ns).attrib["t"] == "inlineStr"
        assert root.find(".//x:row[@r='2']/x:c/x:is/x:t", ns).text == "'" + value
        assert b"<f>" not in archive.read("xl/worksheets/sheet1.xml")


def test_pdf_has_sections_and_valid_pages() -> None:
    pdf = pdf_bytes(
        "Synthetic audit",
        [("Executive summary", "Three posted invoices"), ("Limitations", "No loss assertion")],
    )
    reader = PdfReader(BytesIO(pdf))
    content = "\n".join(page.extract_text() for page in reader.pages)
    assert len(reader.pages) == 1
    for term in ("Synthetic audit", "Executive summary", "Three posted invoices", "Limitations"):
        assert term in content


def test_export_permissions_are_deny_by_default() -> None:
    path = "/api/v1/reports/exports/{kind}.{format}"
    for role in ("admin", "analyst", "auditor"):
        authorize_route(role, "GET", path)
    with pytest.raises(PermissionError):
        authorize_route("viewer", "GET", path)
    with pytest.raises(PermissionError):
        authorize_route("viewer", "GET", "/api/v1/reports/audits/{engagement_id}.pdf")


def test_report_financial_totals_use_posted_headers_once_per_currency() -> None:
    from datetime import date
    from decimal import Decimal
    from types import SimpleNamespace
    from uuid import uuid4

    from app.modules.reporting.downloads import report_sections
    from app.modules.risk.controls.access import Actor

    dataset_id, engagement_id = uuid4(), uuid4()
    engagement = SimpleNamespace(
        id=engagement_id,
        dataset_id=dataset_id,
        title="Synthetic P2P audit",
        scope="Accounts payable",
        period_start=date(2025, 1, 1),
        period_end=date(2025, 12, 31),
        department_id=None,
        business_processes=["Invoice processing"],
    )

    class SessionStub:
        calls = 0
        execute_calls = 0

        def scalar(self, _query):
            self.calls += 1
            return engagement if self.calls == 1 else dataset_id

        def scalars(self, _query):
            return SimpleNamespace(all=lambda: [])

        def execute(self, _query):
            self.execute_calls += 1
            if self.execute_calls == 2:
                return SimpleNamespace(all=lambda: [])
            # Represents grouped posted invoice headers from the source query.
            return SimpleNamespace(
                all=lambda: [
                    ("USD", 2, Decimal("120.30")),
                    ("EUR", 1, Decimal("8.50")),
                ]
            )

    title, sections = report_sections(SessionStub(), Actor(uuid4(), "admin", None), engagement_id)
    assert title == "Synthetic P2P audit"
    summary = dict(sections)["Executive summary"]
    assert "3 posted invoice headers" in summary
    assert "USD 120.30" in summary
    assert "EUR 8.50" in summary
    assert "128.80" not in summary


def test_transaction_extract_uses_dataset_department_and_offset() -> None:
    from types import SimpleNamespace
    from uuid import uuid4

    from sqlalchemy.dialects import postgresql

    from app.modules.reporting.downloads import extract
    from app.modules.risk.controls.access import Actor

    dataset_id, department_id = uuid4(), uuid4()

    class SessionStub:
        query = None

        def scalar(self, _query):
            return dataset_id

        def execute(self, query):
            self.query = query
            return SimpleNamespace(
                all=lambda: [(uuid4(), "SYN-001", "2025-01-01", "10.00", "USD", "posted")]
            )

    session = SessionStub()
    columns, rows = extract(
        session, Actor(uuid4(), "analyst", department_id), dataset_id, "transactions", 10_000
    )
    assert columns[0] == "invoice_id"
    assert len(rows) == 1
    sql = str(
        session.query.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
    )
    assert str(dataset_id) in sql
    assert str(department_id) in sql
    assert "OFFSET 10000" in sql
    assert "LIMIT 10000" in sql


def test_reporting_view_migration_creates_and_reverses_five_views(monkeypatch) -> None:
    import importlib.util
    from pathlib import Path

    revision = (
        Path(__file__).resolve().parents[2] / "backend/alembic/versions/0014_reporting_views.py"
    )
    spec = importlib.util.spec_from_file_location("reporting_views", revision)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    statements = []
    monkeypatch.setattr(module.op, "execute", statements.append)
    module.upgrade()
    assert len(statements) == 5
    assert all(statement.startswith("CREATE VIEW bi_") for statement in statements)
    assert "LEFT JOIN LATERAL" in statements[2]
    statements.clear()
    module.downgrade()
    assert len(statements) == 5
    assert all(statement.startswith("DROP VIEW bi_") for statement in statements)
