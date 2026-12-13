import hashlib

import pytest

from app.modules.findings.workflow.files import MAX_BYTES, validate


def test_original_bytes_hash_and_bom_are_preserved():
    content = b"\xef\xbb\xbfid,amount\ninvoice,-10.2500\n"
    result = validate(content, "original.csv", "text/csv; charset=utf-8")
    assert result["sha256"] == hashlib.sha256(content).hexdigest()
    assert result["size_bytes"] == len(content)
    assert result["malware_scan"] == "not_performed"
    assert (
        validate(b"Original synthetic audit evidence\n", "proof.txt", "text/plain")["media_type"]
        == "text/plain"
    )


@pytest.mark.parametrize(
    "content,filename,media_type",
    [
        (b"", "e.txt", "text/plain"),
        (b"a" * (MAX_BYTES + 1), "e.txt", "text/plain"),
        (b"a", "../e.txt", "text/plain"),
        (b"a", "e\\x.txt", "text/plain"),
        (b"a", "bad\r\nname.txt", "text/plain"),
        (b"a", "e.pdf", "application/pdf"),
        (b"a", "e.txt", "text/html"),
        (b"\xff", "e.txt", "text/plain"),
        (b"bad\x00content", "e.txt", "text/plain"),
        (b"a" * 10001, "e.txt", "text/plain"),
        (b"a,a\n1,2\n", "e.csv", "text/csv"),
        (b"a,b\n1\n", "e.csv", "text/csv"),
        (b"a\n", "e.csv", "text/csv"),
        (b'a\n"unterminated', "e.csv", "text/csv"),
        (b'a\n=HYPERLINK("bad")\n', "e.csv", "text/csv"),
        (b"=SUM(1),b\n1,2\n", "e.csv", "text/csv"),
        (b"a\n\t@CMD\n", "e.csv", "text/csv"),
    ],
)
def test_unsafe_malformed_or_unsupported_attachments_rejected(content, filename, media_type):
    with pytest.raises(ValueError):
        validate(content, filename, media_type)


@pytest.mark.parametrize(
    "content,filename",
    [
        (b"a\n" + b" " * 2000 + b"x\n", "e.csv"),
        (b",b\n1,2\n", "e.csv"),
        (b"bad\x7fcontrol", "e.txt"),
    ],
)
def test_untrimmed_cell_bound_blank_headers_and_delete_control_rejected(content, filename):
    with pytest.raises(ValueError):
        validate(content, filename, "text/csv" if filename.endswith(".csv") else "text/plain")
