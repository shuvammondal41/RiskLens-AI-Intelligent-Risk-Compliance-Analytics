"""Serve the compiled frontend and an actual API on one private loopback port."""

import csv
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles

from app.core.config import Settings
from app.main import create_app


def main():
    with socket.socket() as listener, tempfile.TemporaryDirectory() as tmp:
        listener.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        cfg = Settings(_env_file=None, cors_origins=[url], log_level="WARNING")
        if cfg.environment != "test" or not cfg.db_host.startswith("/tmp/rl-"):
            raise RuntimeError("Use tests/local_qa.py live")
        dist = Path("frontend/dist")
        if not (dist / "index.html").is_file():
            raise RuntimeError("Build frontend before live tests")
        snapshot = Path(tmp) / "snapshot"
        rates = Path(tmp) / "rates.json"
        rates.write_text(json.dumps({"missing_purchase_orders": 0.025}))
        subprocess.run(
            [
                sys.executable,
                "-m",
                "data_generation",
                "generate",
                "--transactions",
                "120",
                "--departments",
                "2",
                "--employees",
                "12",
                "--vendors",
                "20",
                "--anomaly-rates",
                str(rates),
                "--insert-db",
                "--output",
                str(snapshot),
            ],
            check=True,
            timeout=60,
        )
        with (snapshot / "operational/invoices.csv").open(newline="") as source:
            invoice = next(csv.DictReader(source))["invoice_number"]
        credentials_file = Path(tmp) / "demo.json"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "app.modules.identity.seed",
                "--demo",
                "--credentials-file",
                str(credentials_file),
            ],
            env=os.environ | {"ENVIRONMENT": "development"},
            check=True,
            timeout=60,
        )
        admin = next(
            row for row in json.loads(credentials_file.read_text()) if row["role"] == "admin"
        )
        api = create_app(cfg)
        static = StaticFiles(directory=dist)

        async def serve(scope, receive, send):
            if scope["type"] != "http" or scope["path"].startswith("/api/"):
                return await api(scope, receive, send)
            if scope["path"].startswith("/assets/"):
                return await static(scope, receive, send)
            return await FileResponse(dist / "index.html")(scope, receive, send)

        server = uvicorn.Server(uvicorn.Config(serve, log_level="warning", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(0.05)
            if not server.started:
                raise RuntimeError("Live API startup failed")
            with credentials_file.open() as credentials:
                subprocess.run(
                    [sys.executable, "infra/smoke.py", "--url", url, "--invoice-count", "120"],
                    stdin=credentials,
                    check=True,
                    timeout=60,
                )
            env = {
                k: os.environ[k]
                for k in ("PATH", "HOME", "TMPDIR", "PLAYWRIGHT_CHANNEL")
                if k in os.environ
            }
            env.update(
                QA_URL=url,
                QA_EMAIL=admin["email"],
                QA_PASSWORD=admin["password"],
                QA_INVOICE=invoice,
            )

            with subprocess.Popen([sys.executable, "-m", "app.worker", "controls"]) as worker:
                try:
                    subprocess.run(
                        [
                            "node_modules/.bin/playwright",
                            "test",
                            "-c",
                            "tests/live",
                            "--output",
                            tmp + "/browser",
                        ],
                        env=env,
                        check=True,
                        timeout=120,
                    )
                finally:
                    if worker.poll() is None:
                        worker.terminate()
                    try:
                        worker.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        worker.kill()
                        raise
                    if worker.returncode:
                        raise RuntimeError("Control worker failed")
        finally:
            server.should_exit = True
            thread.join(timeout=10)


if __name__ == "__main__":
    main()
