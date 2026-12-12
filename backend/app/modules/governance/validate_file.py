"""Offline synthetic sample workflow. This command performs no database writes."""

import argparse
import hashlib
import json
import mimetypes
from pathlib import Path
from time import perf_counter

from .parsing import MAX_BYTES, parse
from .quality import Policy, validate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument(
        "--reference",
        required=True,
        type=Path,
        help="Trusted synthetic reference JSON, not an uploaded reference file",
    )
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    started = perf_counter()
    with args.file.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    parsed = parse(
        data, args.file.name, mimetypes.guess_type(args.file.name)[0] or "application/octet-stream"
    )
    with args.reference.open("rb") as stream:
        raw_reference = stream.read(MAX_BYTES + 1)
    if len(raw_reference) > MAX_BYTES:
        parser.error("Reference file exceeds 5 MiB")
    reference = json.loads(raw_reference)
    report = validate(parsed.rows, parsed.headers, reference, Policy(as_of=args.as_of))
    report.update(
        {
            "source_sha256": hashlib.sha256(data).hexdigest(),
            "reference_file_sha256": hashlib.sha256(raw_reference).hexdigest(),
            "transformations": parsed.transformations,
            "end_to_end_seconds": perf_counter() - started,
            "context": "offline synthetic CSV/XLSX; no SQL writes or HTTP requests",
        }
    )
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "records_validated",
                    "errors_detected",
                    "rejected_records",
                    "score",
                    "coverage_percent",
                    "duration_seconds",
                    "end_to_end_seconds",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
