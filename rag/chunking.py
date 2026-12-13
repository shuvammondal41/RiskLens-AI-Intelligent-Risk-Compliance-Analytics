import hashlib
import re
from dataclasses import dataclass

from rag.parsing import Page

VERSION = "1.0.0"


@dataclass(frozen=True)
class Chunk:
    index: int
    page: int
    section: str | None
    start: int
    end: int
    text: str
    checksum: str


def chunk(pages: tuple[Page, ...], size: int = 1000, overlap: int = 150) -> list[Chunk]:
    if not 200 <= size <= 2000 or not 0 <= overlap < size // 2:
        raise ValueError("Invalid chunk size/overlap")
    output: list[Chunk] = []
    for page in pages:
        headings = [
            (m.start(), m.group(1).strip()[:160])
            for m in re.finditer(r"(?m)^\s*(?:#{1,4}\s+|\d+[.)]\s+)([^\n]{1,160})$", page.text)
        ]
        start = 0
        while start < len(page.text):
            end = min(start + size, len(page.text))
            if end < len(page.text):
                boundary = page.text.rfind(" ", start + size // 2, end)
                if boundary > start:
                    end = boundary
            text = page.text[start:end]
            if text.strip():
                section = next(
                    (title for offset, title in reversed(headings) if offset <= start), None
                )
                output.append(
                    Chunk(
                        len(output),
                        page.number,
                        section,
                        start,
                        end,
                        text,
                        hashlib.sha256(text.encode()).hexdigest(),
                    )
                )
            if end == len(page.text):
                break
            start = max(start + 1, end - overlap)
    if len(output) > 128:
        raise ValueError("Index is bounded to 128 chunks per document")
    return output
