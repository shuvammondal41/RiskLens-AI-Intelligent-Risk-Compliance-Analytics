"""Invoke with tests/local_qa.py benchmark OUTPUT. Requires a new QA cluster."""

import argparse
import json
import math
import os
import platform
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from threading import Barrier
from time import perf_counter_ns
from uuid import UUID

from fastapi.testclient import TestClient
from pypdf import PdfReader
from sklearn.ensemble import IsolationForest
from sqlalchemy import create_engine, select, text

from app import models
from app.core.config import Settings
from app.core.database import SCHEMA_REVISION
from app.main import create_app
from app.modules.identity.crypto import hash_password
from app.modules.risk.controls.access import Actor
from app.modules.risk.controls.engine import Scope
from app.modules.risk.controls.registry import REGISTRY
from app.modules.risk.controls.service import code_hash, enqueue, worker_once
from data_generation.config import Config
from data_generation.database import load
from data_generation.engine import generate
from data_generation.output import write_dataset
from data_generation.validation import validate
from ml.features import build_features
from ml.inference import predict
from ml.pipeline import Preprocessor
from rag.demo import run

timings = {}


def time_calls(label, count, call, warmup=0):
    for _ in range(warmup):
        call()
    samples = []
    for _ in range(count):
        start = perf_counter_ns()
        value = call()
        samples.append(round((perf_counter_ns() - start) / 1e6, 4))
    summarize(label, samples, warmup)
    return value


def summarize(label, samples, warmup):
    count = len(samples)
    timings[label] = dict(
        n=count,
        warmup=warmup,
        median_ms=median(samples),
        p95_ms=sorted(samples)[math.ceil(0.95 * count) - 1] if count >= 20 else None,
        samples_ms=samples,
    )


def concurrent_check(client, factory, did, config, total, expected_page):
    """Ten distinct signed sessions. Alternate paths at each synchronized wave."""
    users = 10
    warmup = 2
    rounds = 10
    password = secrets.token_urlsafe(24)
    emails = [f"parallel-{i}@example.invalid" for i in range(users)]
    with factory.begin() as session:
        role = session.scalar(select(models.Role.id).where(models.Role.code == "admin"))
        for email in emails:
            user = models.User(
                email=email, display_name="Benchmark", password_hash=hash_password(password)
            )
            session.add(user)
            session.flush()
            session.add(models.UserRole(user_id=user.id, role_id=role))
        indexes = session.scalars(
            text(
                "SELECT indexname FROM pg_indexes WHERE schemaname='public' "
                "AND tablename='invoices' ORDER BY indexname"
            )
        ).all()
    client.headers.pop("Authorization")
    tokens = []
    for email in emails:
        client.cookies.clear()
        response = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
            headers={"Origin": "http://localhost:5173"},
        )
        response.raise_for_status()
        tokens.append(response.json()["access_token"])
    client.cookies.clear()
    assert len(set(tokens)) == users
    barrier = Barrier(users, timeout=30)

    def call(index, wave):
        endpoint = "transactions" if (index + wave) % 2 == 0 else "reports/executive"
        params = (
            {"limit": 50, "offset": config.transactions // 2, "status": "posted"}
            if endpoint == "transactions"
            else {"start": config.start, "end": config.end}
        )
        barrier.wait()
        start = perf_counter_ns()
        response = client.get(
            "/api/v1/" + endpoint,
            params={"dataset_id": did, **params},
            headers={"Authorization": "Bearer " + tokens[index]},
        )
        elapsed = round((perf_counter_ns() - start) / 1e6, 4)
        response.raise_for_status()
        if endpoint == "transactions":
            assert response.json() == expected_page
        else:
            metrics = response.json()["metrics"]
            assert metrics["total_financial_transactions"] == config.transactions
            assert Decimal(metrics["total_transaction_value"]["USD"]) == total
        return endpoint, elapsed

    samples = {"transactions": [], "reports/executive": []}
    with ThreadPoolExecutor(max_workers=users) as pool:
        for wave in range(warmup + rounds):
            futures = [pool.submit(call, index, wave) for index in range(users)]
            for future in futures:
                endpoint, elapsed = future.result()
                if wave >= warmup:
                    samples[endpoint].append(elapsed)
    for endpoint, label in (
        ("transactions", "parallel_transactions"),
        ("reports/executive", "parallel_dashboard"),
    ):
        assert len(samples[endpoint]) == rounds * users // 2
        summarize(label, samples[endpoint], warmup * users // 2)
    return dict(
        users=users,
        rounds=rounds,
        warmup_rounds=warmup,
        failures=users * rounds - sum(map(len, samples.values())),
        invoice_indexes=list(indexes),
    )


def main():
    import io

    if not __debug__:
        raise RuntimeError("Benchmark checks require Python assertions")
    cfg = Settings(_env_file=None, log_level="WARNING")
    if (
        cfg.environment != "test"
        or not cfg.db_host.startswith("/tmp/rl-")
        or not os.path.isdir(cfg.db_host)
    ):
        raise RuntimeError("Use tests/local_qa.py benchmark")
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--all-controls", action="store_true")
    parser.add_argument("--transactions", type=int, choices=(5000, 100000), default=5000)
    args = parser.parse_args()
    output = args.output
    if output.exists():
        raise FileExistsError(output)
    large = args.transactions == 100000
    config = Config(
        transactions=args.transactions,
        vendors=500 if large else 100,
        employees=1000 if large else 100,
        departments=10 if large else 5,
        seed=20261216,
    )
    data = time_calls("generate", 1 if large else 3, lambda: generate(config))
    assert validate(data)["valid"]
    with TemporaryDirectory() as tmp:
        manifest = write_dataset(data, Path(tmp) / "snapshot", "csv")
        loaded = time_calls("ingest", 1, lambda: load(data, manifest, batch_size=1000))
    # Fresh disposable clusters have no planner statistics before autovacuum runs.
    maintenance = create_engine(cfg.database_url(migration=True), hide_parameters=True)
    try:
        with maintenance.begin() as connection:
            for table in models.Base.metadata.sorted_tables:
                if table.name in data.tables:
                    connection.execute(text(f'ANALYZE "{table.name}"'))
    finally:
        maintenance.dispose()
    did = UUID(data.id)
    posted = [i for i in data.tables["invoices"] if i["status"] == "posted"]
    total = sum(i["gross_amount"] for i in posted)
    result = dict(
        timings=timings,
        python=platform.python_version(),
        os=platform.platform(),
        packages={
            k: version(k)
            for k in (
                "Faker",
                "numpy",
                "pandas",
                "scikit-learn",
                "SQLAlchemy",
                "psycopg",
                "pgserver",
            )
        },
        dataset=data.id,
        config=config.payload(),
        config_hash=config.config_hash(),
        schema=SCHEMA_REVISION,
        control_version=REGISTRY["RC-003"].version,
        worker_sha256=code_hash(),
        checksum=manifest["operational_checksum"],
        posted=len(posted),
        transaction_offset=config.transactions // 2,
        row_counts=loaded["row_counts"],
        usd=str(total),
        inserted=sum(v["newly_inserted_rows"] for v in loaded["row_counts"].values()),
    )
    with TestClient(create_app(cfg)) as client:
        factory = client.app.state.session_factory
        password = secrets.token_urlsafe(24)
        with factory.begin() as session:
            row = (
                session.execute(
                    text("""
                SELECT count(*) AS posted, sum(gross_amount) AS gross,
                       count(distinct vendor_id) AS active_vendors,
                       count(distinct department_id) AS active_departments
                FROM invoices WHERE dataset_id=:did AND status='posted'"""),
                    {"did": did},
                )
                .mappings()
                .one()
            )
            assert row["posted"] == len(posted) and row["gross"] == total
            result["database"] = dict(row)
            result["postgres"] = session.scalar(text("SHOW server_version"))
            result["pgvector"] = session.scalar(
                text("SELECT extversion FROM pg_extension WHERE extname='vector'")
            )
            user = models.User(
                email="qa@example.invalid",
                display_name="Synthetic QA",
                password_hash=hash_password(password),
            )
            session.add(user)
            session.flush()
            actor = Actor(user.id, "admin", None)
            session.add(
                models.UserRole(
                    user_id=user.id,
                    role_id=session.scalar(
                        select(models.Role.id).where(models.Role.code == "admin")
                    ),
                )
            )
            eng = models.AuditEngagement(
                dataset_id=did,
                code="QA",
                title="Synthetic invoice review",
                scope="All posted invoices",
                lead_id=user.id,
                period_start=config.start,
                period_end=config.end,
            )
            session.add(eng)
            session.flush()
            eid = eng.id
            for n in range(10):
                session.add(
                    models.AuditFinding(
                        dataset_id=did,
                        engagement_id=eid,
                        title=f"QA finding {n}",
                        description="Synthetic test observation",
                        recommendation="Review approval",
                        severity="high",
                        created_by_id=user.id,
                        owner_id=user.id,
                        due_date=config.end,
                    )
                )
        login = client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": password},
            headers={"Origin": "http://localhost:5173"},
        )
        login.raise_for_status()
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]

        def get(path, **params):
            response = client.get("/api/v1/" + path, params=params)
            response.raise_for_status()
            return response

        scope = Scope(config.start, config.end, datetime(2025, 12, 31, 23, 59, tzinfo=UTC))
        with factory() as session:
            ids = enqueue(session, actor, did, scope, ["RC-003"], {})
        job = time_calls("worker_rc003", 1, lambda: worker_once(factory))
        assert job["status"] == "succeeded"
        with factory() as session:
            sql = text("""SELECT i.id FROM invoices i LEFT JOIN purchase_orders p
                 ON p.id=i.purchase_order_id AND p.dataset_id=i.dataset_id
                 WHERE i.dataset_id=:dataset AND i.status='posted'
                 AND i.invoice_date BETWEEN :start AND :end AND p.id IS NULL""")
            sql_ids = time_calls(
                "sql_rc003",
                50,
                lambda: session.scalars(
                    sql, dict(dataset=did, start=config.start, end=config.end)
                ).all(),
                5,
            )
            published = session.scalars(
                select(models.ControlViolation.invoice_id).where(
                    models.ControlViolation.run_id == UUID(ids[0])
                )
            ).all()
            assert sorted(sql_ids) == sorted(published) and published
            result["exceptions"] = len(published)
        page = time_calls(
            "transaction_api",
            50,
            lambda: get(
                "transactions",
                dataset_id=did,
                limit=50,
                offset=result["transaction_offset"],
                status="posted",
            ),
            5,
        )
        assert len(page.json()) == 50
        paged = get(
            "transactions",
            dataset_id=did,
            limit=50,
            offset=result["transaction_offset"],
            status="posted",
            envelope=True,
        ).json()
        assert paged["total"] == len(posted) and paged["items"] == page.json()
        indicators = time_calls(
            "indicators_api",
            1,
            lambda: get(
                "reports/indicators",
                dataset_id=did,
                start=config.start,
                end=config.end,
                currency="USD",
            ),
        )
        result["indicators"] = indicators.json()["items"]
        assert len(result["indicators"]) == 15
        dashboard = time_calls(
            "dashboard_api",
            30,
            lambda: get("reports/executive", dataset_id=did, start=config.start, end=config.end),
            3,
        )
        metrics = dashboard.json()["metrics"]
        assert metrics["total_financial_transactions"] == len(posted)
        assert Decimal(metrics["total_transaction_value"]["USD"]) == total
        pdf = time_calls("audit_pdf_api", 30, lambda: get(f"reports/audits/{eid}.pdf"), 3)
        reader = PdfReader(io.BytesIO(pdf.content))
        body = " ".join(p.extract_text() for p in reader.pages)
        assert "QA finding 9" in body and format(total, ".4f") in body
        result["pdf_pages"] = len(reader.pages)
        if large:
            result["concurrent"] = concurrent_check(
                client, factory, did, config, total, page.json()
            )
        if args.all_controls:
            from control_reference import compare

            others = [code for code in REGISTRY if code != "RC-003"]
            start = perf_counter_ns()
            with factory() as session:
                pending = enqueue(session, actor, did, scope, others, {})
            completed = set()
            for _ in pending:
                finished = worker_once(factory)
                assert finished and finished["status"] == "succeeded", finished
                completed.add(finished["run_id"])
                print(f"Persisted {len(completed) + 1}/{len(REGISTRY)}", flush=True)
            elapsed = (perf_counter_ns() - start) / 1e9
            assert completed == set(pending)
            runs = dict(zip(others, pending, strict=True)) | {"RC-003": ids[0]}
            with factory() as session:
                result["all_controls"] = compare(session, did, scope.as_of, runs)
            result["all_controls"]["other_19_seconds"] = elapsed
            result["all_controls"]["total_seconds"] = (
                elapsed + timings["worker_rc003"]["median_ms"] / 1000
            )
    invoices, x = build_features(data.tables)
    boundary = sum(str(i["invoice_date"])[:10] < "2025-10-01" for i in invoices)
    assert boundary > 0 and len(x) - boundary >= 100
    assert all(str(i["invoice_date"])[:10] < "2025-10-01" for i in invoices[:boundary])
    prep = Preprocessor().fit(x[:boundary])
    model = IsolationForest(n_estimators=100, random_state=42, n_jobs=1).fit(
        prep.transform(x[:boundary])
    )
    bundle = ({"models": {"isolation_forest": {"threshold": 0.5}}}, model, prep)
    scores = time_calls(
        "inference_100", 100, lambda: predict(bundle, "isolation_forest", x[-100:]), 5
    )
    assert len(scores["scores"]) == 100
    result["train_rows"] = boundary
    answer = time_calls(
        "offline_rag", 50, lambda: run("What purchase order approval is required?"), 5
    )
    assert answer["response"]["citations"]
    result["rag"] = {
        k: answer[k] for k in ("documents_loaded", "chunks_indexed_in_memory", "file_sha256")
    }
    with output.open("x") as f:
        json.dump(result, f, indent=2, default=str)
        f.write("\n")


if __name__ == "__main__":
    main()
