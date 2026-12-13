"""Reproducible shifted synthetic feature data; no model-performance claim."""

import argparse
import csv
import hashlib
import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np

from ml.drift import monitor


def generate(seed: int = 42, rows: int = 2000) -> dict[str, dict[str, list[float | None]]]:
    if not 100 <= rows <= 5000:
        raise ValueError("Use 100..5000 rows per distribution")
    rng = np.random.default_rng(seed)
    reference = {
        "log_amount": rng.normal(7.0, 0.7, rows).tolist(),
        "approval_duration_hours": rng.gamma(2, 4, rows).tolist(),
    }
    stable = {
        "log_amount": rng.normal(7.0, 0.7, rows).tolist(),
        "approval_duration_hours": rng.gamma(2, 4, rows).tolist(),
    }
    shifted = {
        "log_amount": rng.normal(8.4, 0.7, rows).tolist(),
        "approval_duration_hours": [
            None if i % 10 == 0 else float(v) for i, v in enumerate(rng.gamma(4, 6, rows))
        ],
    }
    return {"reference": reference, "stable": stable, "shifted": shifted}


def run(output: Path, seed: int = 42, rows: int = 2000) -> dict[str, Any]:
    started = perf_counter()
    data = generate(seed, rows)
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    hashes = {}
    for name, features in data.items():
        path = output / f"{name}.csv"
        with path.open("x", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(features)
            writer.writerows(zip(*features.values(), strict=True))
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    report = {
        "synthetic_only": True,
        "seed": seed,
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "rows_per_window": rows,
        "stable": monitor(data["reference"], data["stable"]),
        "shifted": monitor(data["reference"], data["shifted"]),
        "performance_degradation": "not_measured",
        "trained_model_called": False,
        "limitations": (
            "Original synthetic feature distributions, not a client dataset "
            "or proof of model degradation"
        ),
        "file_sha256": hashes,
        "executed_at_utc": datetime.now(UTC).isoformat(),
        "source_sha256": {
            name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ("drift.py", "governance_demo.py")
        },
        "duration_seconds": perf_counter() - started,
    }
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--rows", type=int, default=2000)
    args = parser.parse_args()
    report = run(args.output_dir, args.seed, args.rows)
    print(
        json.dumps(
            {
                "rows_per_window": report["rows_per_window"],
                "stable": {k: v["psi"] for k, v in report["stable"]["features"].items()},
                "shifted": {k: v["psi"] for k, v in report["shifted"]["features"].items()},
                "duration_seconds": report["duration_seconds"],
                "performance_degradation": report["performance_degradation"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
