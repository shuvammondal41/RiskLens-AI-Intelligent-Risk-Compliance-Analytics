"""Bounded inert TXT/PDF ingestion. PDF parsing is isolated in a disposable process."""

import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import PurePosixPath

MAX_BYTES = 5 * 1024 * 1024
MAX_CHARS = 100_000
MAX_PAGES = 100
PARSER_VERSION = "1.0.0"


class ParseRejected(ValueError):
    pass


@dataclass(frozen=True)
class Page:
    number: int
    text: str


@dataclass(frozen=True)
class Parsed:
    pages: tuple[Page, ...]
    checksum: str
    media_type: str

    @property
    def text(self) -> str:
        return "\f".join(page.text for page in self.pages)


def validate_name(filename: str) -> None:
    if (
        not filename
        or len(filename) > 160
        or PurePosixPath(filename).name != filename
        or filename in {".", ".."}
        or any(c in filename for c in '\\"')
        or any(ord(c) < 32 or ord(c) == 127 for c in filename)
    ):
        raise ParseRejected("Plain bounded filename required")


def parse(data: bytes, filename: str, media_type: str) -> Parsed:
    validate_name(filename)
    if not 1 <= len(data) <= MAX_BYTES:
        raise ParseRejected("File must contain 1 byte through 5 MiB")
    mime = media_type.split(";", 1)[0].strip().lower()
    suffix = PurePosixPath(filename).suffix.lower()
    pages: tuple[Page, ...]
    if suffix == ".txt" and mime in {"text/plain", "application/octet-stream"}:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeError as exc:
            raise ParseRejected("UTF-8 text required") from exc
        pages = (Page(1, text),)
        mime = "text/plain"
    elif suffix == ".pdf" and mime in {"application/pdf", "application/octet-stream"}:
        if not data.startswith(b"%PDF-"):
            raise ParseRejected("PDF signature required")
        try:
            result = subprocess.run(
                [sys.executable, "-m", "rag.pdf_worker"],
                input=data,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=10,
                check=True,
            )
            decoded = json.loads(result.stdout)
            if not isinstance(decoded, list) or not all(isinstance(text, str) for text in decoded):
                raise ValueError("Invalid worker output")
            pages = tuple(Page(i + 1, text) for i, text in enumerate(decoded))
        except (subprocess.SubprocessError, ValueError, TypeError) as exc:
            raise ParseRejected(
                "PDF rejected, parser unavailable, or extraction limit exceeded"
            ) from exc
        mime = "application/pdf"
    else:
        raise ParseRejected("Only plain text and PDF are supported")
    if (
        not pages
        or len(pages) > MAX_PAGES
        or sum(len(p.text) for p in pages) > MAX_CHARS
        or not any(p.text.strip() for p in pages)
    ):
        raise ParseRejected(
            "Empty/scanned document or text/page limit exceeded; OCR is unavailable"
        )
    if any(any(ord(c) < 32 and c not in "\n\r\t" for c in p.text) for p in pages):
        raise ParseRejected("Unsupported text control characters")
    return Parsed(pages, hashlib.sha256(data).hexdigest(), mime)
