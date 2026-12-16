import io
import zipfile

import pytest

from app.modules.governance.parsing import MAX_BYTES, FileRejected, parse

MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def workbook(sheet=None, extra=None):
    parts = {
        "[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
        "xl/workbook.xml": (
            f'<workbook xmlns="{NS}"><sheets><sheet name="Data" sheetId="1"/></sheets></workbook>'
        ),
        "xl/worksheets/sheet1.xml": sheet
        or f'''<worksheet xmlns="{NS}"><sheetData>
             <row r="1"><c r="A1" t="inlineStr"><is><t>gross_amount</t></is></c></row>
             <row r="2"><c r="A2"><v>100.1234</v></c></row></sheetData></worksheet>''',
    }
    parts.update(extra or {})
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, value in parts.items():
            z.writestr(name, value)
    return out.getvalue()


def test_csv_preserves_strings_and_bom_transformation():
    content = b'\xef\xbb\xbfinvoice_number,gross_amount\r\n" A ",100.1234\r\n'
    p = parse(content, "invoices.csv", "text/csv; charset=utf-8")
    assert p.rows == [{"invoice_number": " A ", "gross_amount": "100.1234"}]
    assert len(p.transformations) == 2


def test_excel_preserves_decimal_lexeme():
    p = parse(workbook(), "invoices.xlsx", MIME)
    assert p.rows == [{"gross_amount": "100.1234"}]


@pytest.mark.parametrize(
    ("data", "filename", "mime"),
    [
        (b"", "x.csv", "text/csv"),
        (b"x" * (MAX_BYTES + 1), "x.csv", "text/csv"),
        (b"a\n1", "../x.csv", "text/csv"),
        (b"a\n1", "x\\x.csv", "text/csv"),
        (b"a\n1", "x.xls", "application/octet-stream"),
        (b"a\n1", "x.csv", "text/html"),
        (b"a\n1", "x.xlsx", MIME),
        (b"PK\x03\x04bad", "x.xlsx", MIME),
        (b"a,a\n1,2", "x.csv", "text/csv"),
        (b"a,b\n1", "x.csv", "text/csv"),
        (b'a\n"unterminated', "x.csv", "text/csv"),
        (b"a\n\x00", "x.csv", "text/csv"),
        (b"a\n\xff", "x.csv", "text/csv"),
        (b"a\n" + b"x" * 2001, "x.csv", "text/csv"),
        (b"a\n" + b"x\n" * 10001, "x.csv", "text/csv"),
    ],
)
def test_malformed_and_unsafe_files(data, filename, mime):
    with pytest.raises(FileRejected):
        parse(data, filename, mime)


@pytest.mark.parametrize(
    "extra",
    [
        {"../evil.xml": "<x/>"},
        {"xl/vbaProject.bin": "malware"},
        {
            "xl/_rels/workbook.xml.rels": '<Relationships><Relationship TargetMode="External" Target="file:///secret"/></Relationships>'
        },
        {"xl/sharedStrings.xml": '<!DOCTYPE x [<!ENTITY e "boom">]><sst>&e;</sst>'},
        {"xl/sharedStrings.xml": "<sst>"},
        {"xl/metadata.xml": "<part>" * 65 + "</part>" * 65},
        {"xl/worksheets/sheet2.xml": "<worksheet/>"},
        {"xl/sharedStrings.xml": "<sst>" + " " * 100000 + "</sst>"},
    ],
)
def test_unsafe_excel_members(extra):
    with pytest.raises(FileRejected):
        parse(workbook(extra=extra), "file.xlsx", MIME)


def test_formula_rejected_csv_preserved_for_rule_review():
    sheet = (
        f'<worksheet xmlns="{NS}"><sheetData><row r="1">'
        '<c r="A1"><f>1+1</f><v>2</v></c></row></sheetData></worksheet>'
    )
    with pytest.raises(FileRejected):
        parse(workbook(sheet), "x.xlsx", MIME)
    assert parse(b"invoice_number\n=1+1\n", "x.csv", "text/csv").rows[0]["invoice_number"] == "=1+1"


def test_rich_shared_strings_ignore_xml_layout_whitespace():
    sheet = (
        f'<worksheet xmlns="{NS}"><sheetData>'
        '<row r="1"><c r="A1" t="inlineStr"><is><t>invoice_number</t></is></c></row>'
        '<row r="2"><c r="A2" t="s"><v>0</v></c></row></sheetData></worksheet>'
    )
    shared = f'<sst xmlns="{NS}"><si>\n  <r><t> INV</t></r>\n  <r><t>-1 </t></r>\n</si></sst>'
    parsed = parse(workbook(sheet, {"xl/sharedStrings.xml": shared}), "x.xlsx", MIME)
    assert parsed.rows[0]["invoice_number"] == " INV-1 "
