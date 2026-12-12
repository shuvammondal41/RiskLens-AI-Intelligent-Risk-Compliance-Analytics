import hashlib
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd

from data_generation.engine import Dataset


def encode(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"Unsupported export type: {type(value).__name__}")


def write_json(path: Path, document: dict) -> None:
    path.write_text(json.dumps(document, default=encode, sort_keys=True, indent=2) + "\n")


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def write_dataset(data: Dataset, destination: Path, output_format: str) -> dict:
    if output_format not in {"csv", "jsonl"}:
        raise ValueError("Output must be csv or jsonl")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.mkdir(mode=0o700)  # Never overwrite an existing dataset, even an empty directory.
    (destination / ".incomplete").touch()
    operational = destination / "operational"
    truth = destination / "ground_truth"
    operational.mkdir()
    truth.mkdir(mode=0o700)
    hashes = {}
    for name, rows in data.tables.items():
        path = operational / f"{name}.{output_format}"
        if output_format == "csv":
            frame = pd.DataFrame(rows)
            for column in frame:
                if isinstance(frame[column].dtype, pd.DatetimeTZDtype):
                    values = frame[column]
                    frame[column] = (
                        values.astype(str)
                        .str.replace(" ", "T", regex=False)
                        .where(values.notna(), None)
                    )
            frame.to_csv(path, index=False, lineterminator="\n")
        else:
            with path.open("w") as output:
                for row in rows:
                    output.write(json.dumps(row, default=encode, sort_keys=True) + "\n")
        hashes[name] = file_hash(path)
    with (truth / "labels.jsonl").open("w") as output:
        for label in data.labels:
            output.write(json.dumps(label, sort_keys=True) + "\n")
    return {
        "file_sha256": hashes,
        "operational_checksum": hashlib.sha256(
            json.dumps(hashes, sort_keys=True).encode()
        ).hexdigest(),
        "labels_sha256": file_hash(truth / "labels.jsonl"),
        "format": output_format,
    }
