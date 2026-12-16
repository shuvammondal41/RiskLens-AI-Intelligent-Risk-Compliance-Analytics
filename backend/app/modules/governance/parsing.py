"""No file paths, formula execution, archive extraction, or implicit cell coercion."""

import csv
import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import PurePath
from xml.etree import ElementTree as ET

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000
MAX_COLUMNS = 32
MAX_CELL = 2_000
MAX_EXPANDED = 32 * 1024 * 1024
PARSER_VERSION = "1.0.1"
MIMES = {
    ".csv": {"text/csv", "application/csv", "application/octet-stream"},
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/octet-stream",
    },
}
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class FileRejected(ValueError):
    """Safe public failure reason, never includes source cell contents."""


@dataclass(frozen=True)
class Parsed:
    headers: list[str]
    rows: list[dict[str, str]]
    transformations: list[dict[str, str]]


def _xml(data: bytes, remaining: int) -> tuple[ET.Element, int]:
    # Restrict XML encodings so DTD scanning cannot be bypassed with UTF-16/32.
    try:
        source = data.decode("utf-8")
    except UnicodeError as exc:
        raise FileRejected("Workbook XML must be UTF-8") from exc
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", source, re.I) or "\x00" in source:
        raise FileRejected("XML declarations/entities prohibited")
    try:
        # Bound object growth across all parts, including irrelevant metadata.
        parser = ET.XMLPullParser(events=("start", "end"))
        depth = 0
        root = None
        for offset in range(0, len(source), 16384):
            parser.feed(source[offset : offset + 16384])
            for item in parser.read_events():
                if len(item) != 2 or not isinstance(item[1], ET.Element):
                    raise FileRejected("Invalid XML event")
                event, node = item[0], item[1]
                if event == "start":
                    if root is None:
                        root = node
                    depth += 1
                    remaining -= 1
                    if depth > 64 or remaining < 0:
                        raise FileRejected("Workbook XML complexity limit exceeded")
                else:
                    depth -= 1
        parser.close()
        if root is None:
            raise FileRejected("Empty workbook XML")
        return root, remaining
    except ET.ParseError as exc:
        raise FileRejected("Malformed workbook XML") from exc


def _excel(data: bytes) -> list[list[str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            names = [i.filename for i in infos]
            if len(infos) > 100 or len(names) != len(set(names)):
                raise FileRejected("Invalid workbook archive inventory")
            if sum(i.file_size for i in infos) > MAX_EXPANDED:
                raise FileRejected("Workbook expansion limit exceeded")
            for info in infos:
                path = info.filename
                if (
                    info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    or info.flag_bits & 1
                    or path.startswith("/")
                    or "\\" in path
                    or ".." in path.split("/")
                    or not path.endswith((".xml", ".rels"))
                    or info.file_size > MAX_EXPANDED
                    or info.file_size > max(1, info.compress_size) * 200
                ):
                    raise FileRejected("Unsafe workbook archive member")
            required = {"[Content_Types].xml", "xl/workbook.xml", "xl/worksheets/sheet1.xml"}
            if not required <= set(names):
                raise FileRejected("Unsupported workbook structure")
            parts: dict[str, ET.Element] = {}
            remaining = 1_000_000
            for name in names:
                parts[name], remaining = _xml(archive.read(name), remaining)
            for name, root in parts.items():
                if any(e.attrib.get("TargetMode", "").lower() == "external" for e in root.iter()):
                    raise FileRejected("External workbook relationships prohibited")
                if any(
                    e.tag.rsplit("}", 1)[-1]
                    in {"f", "externalReference", "oleObject", "mergeCell", "rPh"}
                    for e in root.iter()
                ):
                    raise FileRejected("Formulas and embedded objects prohibited")
                if name == "[Content_Types].xml" and any(
                    "macro" in str(e.attrib).lower() for e in root.iter()
                ):
                    raise FileRejected("Macro-enabled workbooks prohibited")
            sheets = parts["xl/workbook.xml"].findall(f"{NS}sheets/{NS}sheet")
            if len(sheets) != 1 or sheets[0].attrib.get("state", "visible") != "visible":
                raise FileRejected("Exactly one visible worksheet required")
            if any(
                n.startswith("xl/worksheets/") and n != "xl/worksheets/sheet1.xml" for n in names
            ):
                raise FileRejected("Additional worksheets prohibited")
            shared = []
            if "xl/sharedStrings.xml" in parts:
                shared = [
                    "".join(t.text or "" for t in e.iter(f"{NS}t"))
                    for e in parts["xl/sharedStrings.xml"].findall(f"{NS}si")
                ]
                if len(shared) > MAX_ROWS * MAX_COLUMNS:
                    raise FileRejected("Shared string limit exceeded")
            grid: list[list[str]] = []
            expected = 1
            for row in parts["xl/worksheets/sheet1.xml"].findall(f"{NS}sheetData/{NS}row"):
                if len(grid) > MAX_ROWS or int(row.attrib.get("r", "0")) != expected:
                    raise FileRejected("Rows must be contiguous and bounded")
                expected += 1
                values: dict[int, str] = {}
                for cell in row:
                    ref = cell.attrib.get("r", "")
                    match = re.fullmatch(r"([A-Z]{1,2})([1-9][0-9]*)", ref)
                    if not match or int(match[2]) != expected - 1:
                        raise FileRejected("Invalid cell reference")
                    col = 0
                    for char in match[1]:
                        col = col * 26 + ord(char) - 64
                    if col > MAX_COLUMNS or col in values:
                        raise FileRejected("Duplicate or out-of-bounds cell")
                    kind = cell.attrib.get("t", "n")
                    val = cell.find(f"{NS}v")
                    value = val.text or "" if val is not None else ""
                    if kind == "s":
                        idx = int(value)
                        if idx < 0 or idx >= len(shared):
                            raise FileRejected("Invalid shared string reference")
                        value = shared[idx]
                    elif kind == "inlineStr":
                        value = "".join(e.text or "" for e in cell.iter(f"{NS}t"))
                    elif kind not in {"n", "str", "b", "d"}:
                        raise FileRejected("Unsupported Excel cell type")
                    values[col] = value
                grid.append([values.get(c, "") for c in range(1, max(values, default=0) + 1)])
            # Sparse trailing cells are blanks, never silently dropped rows.
            width = len(grid[0]) if grid else 0
            return [r + [""] * max(0, width - len(r)) for r in grid]
    except FileRejected:
        raise
    except (zipfile.BadZipFile, RuntimeError, ValueError, KeyError, OverflowError) as exc:
        raise FileRejected("Malformed Excel workbook") from exc


def parse(data: bytes, filename: str, content_type: str) -> Parsed:
    if not data or len(data) > MAX_BYTES:
        raise FileRejected("File must contain 1 byte to 5 MiB")
    if (
        not filename
        or any(ord(c) < 32 for c in filename)
        or len(filename) > 160
        or PurePath(filename).name != filename
        or "\\" in filename
    ):
        raise FileRejected("A plain filename is required")
    suffix = PurePath(filename).suffix.lower()
    if suffix not in MIMES or content_type.split(";", 1)[0].strip().lower() not in MIMES[suffix]:
        raise FileRejected("Only CSV and XLSX with supported content types are accepted")
    steps = [{"step": "decode", "version": PARSER_VERSION, "format": suffix[1:]}]
    if suffix == ".xlsx":
        if not data.startswith(b"PK\x03\x04"):
            raise FileRejected("XLSX signature required")
        grid = _excel(data)
        steps.append({"step": "cells_as_source_text", "date_policy": "ISO dates required"})
    else:
        try:
            text = data.decode("utf-8-sig")
            if "\x00" in text or text.startswith("PK"):
                raise FileRejected("Invalid CSV content")
            grid = []
            for row in csv.reader(io.StringIO(text, newline=""), strict=True):
                if len(grid) > MAX_ROWS:
                    raise FileRejected("Row limit exceeded")
                grid.append(row)
        except (UnicodeError, csv.Error) as exc:
            raise FileRejected("Malformed UTF-8 CSV") from exc
        if data.startswith(b"\xef\xbb\xbf"):
            steps.append({"step": "remove_utf8_bom", "scope": "encoding only"})
    if len(grid) < 2 or len(grid) - 1 > MAX_ROWS:
        raise FileRejected("Header and 1 to 10000 data rows required")
    headers = grid[0]
    if (
        not headers
        or len(headers) > MAX_COLUMNS
        or len(set(headers)) != len(headers)
        or any(not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", h) for h in headers)
    ):
        raise FileRejected("Unique lowercase identifier headers required")
    for row in grid[1:]:
        if len(row) != len(headers) or any(len(v) > MAX_CELL for v in row):
            raise FileRejected("Ragged row or cell size limit exceeded")
        if any(any(ord(c) < 32 and c not in "\n\r\t" for c in v) for v in row):
            raise FileRejected("Unsupported control characters")
    return Parsed(headers, [dict(zip(headers, r, strict=True)) for r in grid[1:]], steps)
