import argparse
import json
import platform
import sys
from datetime import UTC, date, datetime
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from time import perf_counter

from data_generation import SCHEMA_REVISION, VERSION
from data_generation.config import Config


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        description="RiskLens synthetic data only; no real client/organization records."
    )
    root.add_argument("--version", action="version", version=VERSION)
    commands = root.add_subparsers(dest="command", required=True)
    generate = commands.add_parser(
        "generate", help="Generate and validate a reproducible P2P dataset"
    )
    for name, default in (
        ("seed", 42),
        ("transactions", 100_000),
        ("vendors", 500),
        ("employees", 1000),
        ("departments", 10),
        ("batch-size", 5000),
    ):
        generate.add_argument(f"--{name}", type=int, default=default)
    generate.add_argument("--anomaly-rate", type=float, default=0.05)
    generate.add_argument(
        "--anomaly-rates", type=Path, help="JSON object of per-scenario population rates"
    )
    generate.add_argument("--start", type=date.fromisoformat, default=date(2025, 1, 1))
    generate.add_argument("--end", type=date.fromisoformat, default=date(2025, 12, 31))
    generate.add_argument("--currency", default="USD")
    generate.add_argument("--format", choices=["csv", "jsonl"], default="csv")
    generate.add_argument("--output", type=Path)
    generate.add_argument("--insert-db", action="store_true")
    reset = commands.add_parser(
        "reset", help="Delete one unreferenced synthetic dataset with explicit confirmation"
    )
    reset.add_argument("--dataset-id", required=True)
    reset.add_argument("--confirm", help="Exact phrase: RESET dataset-UUID")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "reset":
            from data_generation.database import reset

            print(json.dumps(reset(args.dataset_id, args.confirm), sort_keys=True))
            return 0
        rates = json.loads(args.anomaly_rates.read_text()) if args.anomaly_rates else {}
        if not isinstance(rates, dict):
            raise ValueError("Anomaly-rates file must be a JSON object")
        config = Config(
            seed=args.seed,
            transactions=args.transactions,
            vendors=args.vendors,
            employees=args.employees,
            departments=args.departments,
            start=args.start,
            end=args.end,
            anomaly_rate=args.anomaly_rate,
            anomaly_rates=rates,
            currency=args.currency,
        )
        if not 1 <= args.batch_size <= 50_000:
            raise ValueError("Batch size must be 1..50000")
        from data_generation.engine import generate
        from data_generation.output import write_dataset, write_json
        from data_generation.validation import validate

        target = args.output or Path("data/processed") / f"synthetic-{config.dataset_id()}"
        if target.exists():
            raise ValueError("Output directory already exists; select a new --output")
        started = perf_counter()
        data = generate(config)
        generation_seconds = perf_counter() - started
        started_validation = perf_counter()
        validation = validate(data)
        validation_seconds = perf_counter() - started_validation
        if not validation["valid"]:
            raise ValueError(f"Generated data failed validation: {validation['errors']}")
        started_export = perf_counter()
        export = write_dataset(data, target, args.format)
        metadata = {
            "synthetic": True,
            "disclaimer": "Synthetic records; not a real client or organization.",
            "dataset_id": data.id,
            "generator_version": VERSION,
            "schema_revision": SCHEMA_REVISION,
            "config": config.payload(),
            "config_hash": config.config_hash(),
            "department_budgets": data.budgets,
            "generated_at": datetime.now(UTC).isoformat(),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "generation_seconds": generation_seconds,
            "validation_seconds": validation_seconds,
            "export_seconds": perf_counter() - started_export,
            "export": export,
            "database": {"status": "not_requested", "load_seconds": None, "row_counts": None},
        }
        write_json(target / "validation_report.json", validation)
        if args.insert_db:
            try:
                from data_generation.database import load

                metadata["database"] = load(data, export, batch_size=args.batch_size)
            except Exception as exc:
                metadata["database"] = {
                    "status": "failed",
                    "load_seconds": None,
                    "row_counts": None,
                    "error_type": type(exc).__name__,
                }
                write_json(target / "metadata.json", metadata)
                print(
                    "Database load failed; no success/count claim. "
                    "Files retained; inspect metadata.json.",
                    file=sys.stderr,
                )
                return 1
        metadata["total_seconds"] = perf_counter() - started
        write_json(target / "metadata.json", metadata)
        (target / ".incomplete").unlink()
        print(
            json.dumps(
                {
                    "output": str(target),
                    "dataset_id": data.id,
                    "invoice_headers": validation["invoice_headers"],
                    "generation_seconds": generation_seconds,
                    "unique_labelled_invoices": validation["unique_labelled_invoices"],
                    "database_status": metadata["database"]["status"],
                },
                sort_keys=True,
            )
        )
        return 0
    except (ImportError, PackageNotFoundError) as exc:
        print(
            f"Missing dependency: {getattr(exc, 'name', None) or type(exc).__name__}. "
            "Install .[data] (and backend dependencies for DB operations).",
            file=sys.stderr,
        )
        return 2
    except (ValueError, TypeError, OSError) as exc:
        print(f"Configuration/output error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        # Never print driver DSNs, SQL parameters or environment contents.
        print(
            f"Operation failed ({type(exc).__name__}); database success is unverified.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
