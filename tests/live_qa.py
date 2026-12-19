"""Serve the compiled frontend and an actual API on one private loopback port."""

import csv
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles

from app.core.config import Settings
from app.main import create_app


def query(sql, database="risklens"):
    return subprocess.check_output(
        ["psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-d", database, "-c", sql],
        text=True,
        timeout=20,
    ).strip()


def verify_restore(tmp):
    dump = str(Path(tmp) / "trial.dump")
    check = """
        SELECT json_build_object(
            'invoices', count(*), 'gross', sum(gross_amount)::text,
            'documents', (SELECT count(*) FROM compliance_documents WHERE status='published'),
            'chunks', (SELECT count(*) FROM document_chunks),
            'roles', (SELECT json_agg(code ORDER BY code) FROM roles),
            'exceptions', (SELECT count(*) FROM control_violations),
            'revision', (SELECT version_num FROM alembic_version)
        ) FROM invoices
    """
    expected = json.loads(query(check))
    subprocess.run(["pg_dump", "-Fc", "-f", dump, "-d", "risklens"], check=True, timeout=60)
    query("CREATE DATABASE restore_drill", "postgres")
    subprocess.run(
        ["pg_restore", "--exit-on-error", "--single-transaction", "-d", "restore_drill", dump],
        check=True,
        timeout=60,
    )
    restored = json.loads(query(check, "restore_drill"))
    if expected != restored or restored["documents"] == 0 or restored["chunks"] == 0:
        raise RuntimeError("Restored data did not reconcile")
    print("Reconciled restore", json.dumps(restored))
    if path := os.getenv("QA_RESTORE_REPORT"):
        Path(path).write_text(json.dumps(restored, indent=2) + "\n")


def workflow_accounts(url, admin):
    """Provision independent staff through the same HTTP boundaries as the UI."""
    department = query("SELECT department_id FROM invoices ORDER BY id LIMIT 1")
    accounts = {"QA_DEPARTMENT": department}
    with httpx.Client(base_url=url + "/api/v1/", headers={"Origin": url}, timeout=20) as client:
        login = client.post("auth/login", json={k: admin[k] for k in ("email", "password")})
        login.raise_for_status()
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        for name, role in (
            ("operations", "admin"),
            ("lead", "auditor"),
            ("reviewer", "auditor"),
            ("owner", "analyst"),
            ("viewer", "viewer"),
        ):
            credentials = {
                "email": name + "@audit.example.invalid",
                "password": secrets.token_urlsafe(24),
            }
            created = client.post(
                "users",
                json={
                    **credentials,
                    "display_name": name.title(),
                    "role": role,
                    "department_id": department if role != "admin" else None,
                },
            )
            created.raise_for_status()
            for field, value in {**credentials, "id": created.json()["id"]}.items():
                accounts[f"QA_{name.upper()}_{field.upper()}"] = value
        policy = client.get("risk-policies/template")
        policy.raise_for_status()
        client.post(
            "risk-policies", json={"configuration": policy.json()["configuration"]}
        ).raise_for_status()
    return accounts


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
        auditor = next(
            row for row in json.loads(credentials_file.read_text()) if row["role"] == "auditor"
        )
        admin_id = query(
            "SELECT u.id FROM users u JOIN user_roles ur ON u.id=ur.user_id "
            "JOIN roles r ON ur.role_id=r.id WHERE r.code='admin'"
        )
        subprocess.run(
            [sys.executable, "-m", "app.modules.intelligence.copilot.seed", "--admin-id", admin_id],
            env=os.environ | {"ENVIRONMENT": "development"},
            check=True,
            timeout=60,
        )
        api = create_app(cfg)
        static = StaticFiles(directory=dist)

        async def serve(scope, receive, send):
            if scope["type"] != "http" or scope["path"].startswith("/api/"):
                return await api(scope, receive, send)
            if scope["path"].startswith("/assets/") or scope["path"] == "/risklens.svg":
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
                for k in ("PATH", "HOME", "TMPDIR", "PLAYWRIGHT_CHANNEL", "QA_SCREENSHOTS")
                if k in os.environ
            }
            env.update(workflow_accounts(url, admin))
            env.update(
                QA_URL=url,
                QA_EMAIL=env["QA_OPERATIONS_EMAIL"],
                QA_PASSWORD=env["QA_OPERATIONS_PASSWORD"],
                QA_MANAGER_EMAIL=admin["email"],
                QA_MANAGER_PASSWORD=admin["password"],
                QA_INVOICE=invoice,
                QA_AUDITOR_EMAIL=auditor["email"],
                QA_AUDITOR_PASSWORD=auditor["password"],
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
                        timeout=240,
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
        verify_restore(tmp)


if __name__ == "__main__":
    main()
