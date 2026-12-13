"""No network, shell, filenames, or PDF actions. Parent enforces a ten-second wall limit."""

import io
import json
import resource
import sys


def main() -> None:
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    if sys.platform.startswith("linux"):
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    from pypdf import PdfReader

    from rag.parsing import MAX_BYTES, MAX_CHARS, MAX_PAGES

    raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("size")
    reader = PdfReader(io.BytesIO(raw), strict=True)
    root = reader.trailer["/Root"]
    if reader.is_encrypted or any(k in root for k in ("/OpenAction", "/AA", "/AcroForm", "/Names")):
        raise ValueError("active/encrypted PDF")
    if not 1 <= len(reader.pages) <= MAX_PAGES:
        raise ValueError("pages")
    pages = []
    length = 0
    for page in reader.pages:
        if any(k in page for k in ("/AA", "/Annots")):
            raise ValueError("annotations")
        text = page.extract_text() or ""
        length += len(text)
        if length > MAX_CHARS:
            raise ValueError("text limit")
        pages.append(text)
    sys.stdout.write(json.dumps(pages))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # No parser exceptions or document text go to parent logs.
        sys.exit(2)
