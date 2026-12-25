"""Run tests or benchmarks on a fresh, socket-only PostgreSQL cluster with pgvector."""

import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> None:
    import pgserver

    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    binaries = Path(pgserver.__file__).parent / "pginstall/bin"
    with tempfile.TemporaryDirectory(prefix="rl-", dir="/tmp") as directory:
        env = {
            key: val
            for key, val in os.environ.items()
            if not key.startswith("PG") and key != "AUTH_SIGNING_KEY"
        }
        env.update(
            PATH=f"{binaries}:{env['PATH']}",
            PGHOST=directory,
            PGPORT="5432",
            PGUSER="risklens_bootstrap",
            POSTGRES_USER="risklens_bootstrap",
            POSTGRES_DB="risklens",
            DB_HOST=directory,
            DB_NAME="risklens",
            DB_PORT="5432",
            DB_USER="risklens_app",
            MIGRATION_USER="risklens_owner",
            ENVIRONMENT="test",
            POSTGRES_PASSWORD=secrets.token_hex(24),
            DB_PASSWORD=secrets.token_hex(24),
            MIGRATION_PASSWORD=secrets.token_hex(24),
            RUN_DB_TESTS="1",
            RUN_MIGRATION_TESTS="1",
            RUN_GENERATOR_DB_TESTS="1",
            RUN_QUALITY_SCALE="1",
            RUN_GENERATOR_BENCHMARK="1",
            QUALITY_REPORT=f"{directory}/quality.json",
            RAG_PROVIDER="offline",
            RAG_ALLOW_EXTERNAL="false",
            PYTHONPATH=f"{root}/backend:{root}:" + env.get("PYTHONPATH", ""),
        )

        def run(*args: str) -> None:
            subprocess.run(args, env=env, check=True)

        data = directory + "/db"
        run("initdb", "-D", data, "-U", env["PGUSER"], "-A", "trust", "--locale=C", "-E", "UTF8")
        run(
            "pg_ctl",
            "-D",
            data,
            "-l",
            directory + "/pg.log",
            "-o",
            f"-k {directory} -c listen_addresses='' -c timezone=UTC",
            "-w",
            "start",
        )
        try:
            run("psql", "-X", "-d", "postgres", "-c", "CREATE DATABASE risklens")
            run("sh", "infra/postgres/init.sh")
            run(sys.executable, "-m", "alembic", "upgrade", "head")
            if sys.argv[1:2] == ["live"]:
                env["AUTH_SIGNING_KEY"] = secrets.token_hex(32)
                run(sys.executable, "tests/live_qa.py")
            elif sys.argv[1:] == ["worker-budget"]:
                env["AUTH_SIGNING_KEY"] = secrets.token_hex(32)
                run(
                    sys.executable,
                    "-m",
                    "data_generation",
                    "generate",
                    "--seed",
                    "20261216",
                    "--transactions",
                    "100000",
                    "--output",
                    directory + "/ledger",
                    "--insert-db",
                )
                run("psql", "-X", "-d", "risklens", "-v", "ON_ERROR_STOP=1", "-c", "ANALYZE")
                run(sys.executable, "tests/worker_budget.py")
            elif sys.argv[1:2] == ["benchmark"]:
                env["AUTH_SIGNING_KEY"] = secrets.token_hex(32)
                run(sys.executable, "tests/benchmark.py", *sys.argv[2:])
            else:
                run(sys.executable, "-m", "pytest", *sys.argv[1:])
        finally:
            run("pg_ctl", "-D", data, "-m", "fast", "-w", "stop")


if __name__ == "__main__":
    main()
