# ruff: noqa: E501
"""Small, deterministic download encoders with no third-party rendering runtime."""

import csv
import io
import re
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZIP_DEFLATED, ZipFile


def safe_cell(value: object) -> str:
    if value is None:
        return ""
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", str(value))
    # Leading whitespace and control characters can conceal spreadsheet expressions.
    if re.match(r"^[\s\ufeff\u200b-\u200f]*[=+@\-\t\r\n＝＋－＠]", value):
        return "'" + value
    return value


def csv_bytes(columns: list[str], rows: list[list[object]]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(columns)
    writer.writerows([[safe_cell(cell) for cell in row] for row in rows])
    return output.getvalue().encode("utf-8-sig")


def xlsx_bytes(columns: list[str], rows: list[list[object]]) -> bytes:
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    root = Element("worksheet", xmlns=ns)
    sheet = SubElement(root, "sheetData")
    all_rows: list[list[object]] = [list(columns), *rows]
    for index, values in enumerate(all_rows, start=1):
        row = SubElement(sheet, "row", r=str(index))
        for col, value in enumerate(values):
            cell = SubElement(row, "c", r=f"{_column(col)}{index}", t="inlineStr")
            inline = SubElement(cell, "is")
            SubElement(inline, "t").text = safe_cell(value)
    out = io.BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        )
        archive.writestr(
            "_rels/.rels",
            '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        )
        archive.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Data" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml", tostring(root, encoding="utf-8", xml_declaration=True)
        )
    return out.getvalue()


def _column(index: int) -> str:
    result = ""
    while True:
        index, rem = divmod(index, 26)
        result = chr(65 + rem) + result
        if not index:
            return result
        index -= 1


def pdf_bytes(title: str, sections: list[tuple[str, str]]) -> bytes:
    """Write a paginated text PDF; sanitize non-Latin1 glyphs for standard Helvetica."""
    import textwrap

    lines: list[tuple[str, bool]] = [(title, True)]
    for heading, body in sections:
        lines.append(("", False))
        lines.append((heading, True))
        for paragraph in str(body).splitlines() or [""]:
            lines.extend((line, False) for line in textwrap.wrap(paragraph, width=92) or [""])
    pages = [lines[i : i + 48] for i in range(0, len(lines), 48)] or [[]]
    objects: list[bytes] = [b""]

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects) - 1

    catalog = add(b"")
    page_tree = add(b"")
    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    for page_index, page_lines in enumerate(pages, 1):
        commands = [b"BT", b"/F1 10 Tf", b"13 TL", b"50 790 Td"]
        for page_line, is_heading in page_lines:
            if is_heading:
                commands.append(b"/F1 12 Tf")
            else:
                commands.append(b"/F1 10 Tf")
            normalized = page_line.encode("latin-1", "replace").decode("latin-1")
            escaped = normalized.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            commands.append(f"({escaped}) Tj T*".encode("latin-1"))
        commands.extend(
            [b"ET", f"BT /F1 9 Tf 50 40 Td (Page {page_index} of {len(pages)}) Tj ET".encode()]
        )
        stream = b"\n".join(commands)
        content_id = add(
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
        )
        page_ids.append(
            add(
                f"<< /Type /Page /Parent {page_tree} 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 {font} 0 R >> >> /Contents {content_id} 0 R >>".encode()
            )
        )
    objects[page_tree] = (
        f"<< /Type /Pages /Kids [{' '.join(f'{i} 0 R' for i in page_ids)}] /Count {len(page_ids)} >>".encode()
    )
    objects[catalog] = f"<< /Type /Catalog /Pages {page_tree} 0 R >>".encode()
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, object_body in enumerate(objects[1:], 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode() + object_body + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(objects)} /Root {catalog} 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    )
    return bytes(output)
