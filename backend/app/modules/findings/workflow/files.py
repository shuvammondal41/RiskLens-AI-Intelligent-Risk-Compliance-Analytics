"""Bounded original TXT/CSV evidence, never rendered or interpreted as active content."""

import csv
import hashlib
import io
import re
from pathlib import PurePosixPath

MAX_BYTES = 5 * 1024 * 1024
VERSION = "1.0.0"


def validate(content: bytes, filename: str, media_type: str) -> dict[str, str | int]:
    if not 1 <= len(content) <= MAX_BYTES:
        raise ValueError("Evidence must contain 1 byte through 5 MiB")
    if (
        not filename
        or len(filename) > 160
        or filename in {".", ".."}
        or any(c in filename for c in '/\\"')
        or any(ord(c) < 32 or ord(c) == 127 for c in filename)
    ):
        raise ValueError("Plain evidence filename required")
    extension = PurePosixPath(filename).suffix.lower()
    allowed = {
        ".txt": {"text/plain", "application/octet-stream"},
        ".csv": {"text/csv", "application/octet-stream"},
    }
    if extension not in allowed or media_type.split(";", 1)[0].lower() not in allowed[extension]:
        raise ValueError("Only UTF-8 TXT and CSV evidence is supported")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("UTF-8 evidence required") from exc
    if any((ord(c) < 32 and c not in "\r\n\t") or ord(c) == 127 for c in text) or any(
        len(line) > 10000 for line in text.splitlines()
    ):
        raise ValueError("Binary/control content or excessive line length rejected")
    if extension == ".csv":
        try:
            rows = csv.reader(io.StringIO(text, newline=""), strict=True)
            header = next(rows)
            if (
                not header
                or len(header) > 64
                or len(set(header)) != len(header)
                or any(not h.strip() for h in header)
            ):
                raise ValueError("CSV needs distinct headers, maximum 64 columns")
            from itertools import chain

            count = -1
            for row in chain((header,), rows):
                count += 1
                if count > 50000 or len(row) != len(header):
                    raise ValueError("CSV row/column bound violated")
                for cell in row:
                    if len(cell) > 2000:
                        raise ValueError("CSV cell exceeds 2000 characters")
                    cell = cell.lstrip()
                    if len(cell) > 2000 or (
                        cell.startswith(("=", "+", "-", "@"))
                        and not re.fullmatch(r"[-+]?[0-9]+(?:\.[0-9]+)?", cell)
                    ):
                        raise ValueError(
                            "CSV formula or oversized cell rejected, original file unchanged"
                        )
            if count == 0:
                raise ValueError("CSV must contain a data row")
        except (csv.Error, StopIteration) as exc:
            raise ValueError("Malformed evidence CSV") from exc
    return {
        "filename": filename,
        "media_type": "text/csv" if extension == ".csv" else "text/plain",
        "size_bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "parser_version": VERSION,
        "malware_scan": "not_performed",
    }
