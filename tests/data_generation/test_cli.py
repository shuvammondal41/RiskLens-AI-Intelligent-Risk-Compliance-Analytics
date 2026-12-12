import json
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from data_generation.cli import main
from data_generation.config import Config
from data_generation.database import require_confirmation, reset


def test_invalid_configurations_rejected() -> None:
    for changes in (
        {"anomaly_rate": float("nan")},
        {"anomaly_rates": {"unknown": 0.1}},
        {"employees": 2},
        {"transactions": 0},
        {"currency": "usd"},
        {"anomaly_rates": {"duplicate_invoices": 0.8}},
        {"anomaly_rate": True},
    ):
        with pytest.raises(ValueError):
            replace(Config(), **changes)


def test_reset_requires_exact_dataset_confirmation_before_database_access() -> None:
    target = str(uuid4())
    with pytest.raises(ValueError, match="requires --confirm"):
        reset(target, None)
    with pytest.raises(ValueError):
        require_confirmation(target, f"RESET {uuid4()}")
    assert str(require_confirmation(target, f"RESET {target}")) == target


def test_cli_writes_metadata_validation_and_never_overwrites(names_stub, tmp_path: Path) -> None:
    output = tmp_path / "dataset"
    args = [
        "generate",
        "--transactions",
        "64",
        "--vendors",
        "8",
        "--employees",
        "12",
        "--departments",
        "2",
        "--anomaly-rate",
        "0",
        "--output",
        str(output),
    ]
    assert main(args) == 0
    assert (output / "metadata.json").exists()
    assert (output / "validation_report.json").exists()
    assert not (output / ".incomplete").exists()
    assert main(args) == 2


def test_database_failure_never_fabricates_counts(
    names_stub, tmp_path: Path, monkeypatch, capsys
) -> None:
    from data_generation import database

    def fail(*args, **kwargs):
        raise RuntimeError("private driver details must not be printed")

    monkeypatch.setattr(database, "load", fail)
    output = tmp_path / "failed-db"
    assert (
        main(
            [
                "generate",
                "--transactions",
                "32",
                "--vendors",
                "8",
                "--employees",
                "12",
                "--departments",
                "2",
                "--anomaly-rate",
                "0",
                "--insert-db",
                "--output",
                str(output),
            ]
        )
        == 1
    )
    report = json.loads((output / "metadata.json").read_text())
    assert report["database"]["status"] == "failed"
    assert report["database"]["row_counts"] is None
    assert report["database"]["load_seconds"] is None
    assert "private driver details" not in capsys.readouterr().err
    assert (output / ".incomplete").exists()
