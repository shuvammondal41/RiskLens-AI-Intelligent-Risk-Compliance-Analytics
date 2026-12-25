"""Measure an isolated worker after ingestion. Run via tests/local_qa.py worker-budget."""

import json
import os
import resource
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from time import monotonic
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app import models
from app.core.config import Settings
from app.core.database import create_database
from app.modules.risk.controls.access import Actor
from app.modules.risk.controls.engine import Scope
from app.modules.risk.controls.registry import REGISTRY
from app.modules.risk.controls.service import code_hash, enqueue, worker_once
from tests.control_reference import compare


def main() -> None:
    cfg = Settings(_env_file=None)
    isolated = cfg.db_host.startswith("/tmp/rl-") or (
        cfg.db_host == "db" and os.getenv("RISK_DISPOSABLE_BENCHMARK") == "1"
    )
    if not __debug__ or cfg.environment != "test" or not isolated:
        raise RuntimeError("Use tests/local_qa.py worker-budget on a fresh QA database")
    if cfg.db_host == "db":
        # Prove the hosted benchmark is constrained even if Compose defaults change.
        cgroup = Path("/sys/fs/cgroup")
        quota, period = map(int, (cgroup / "cpu.max").read_text().split())
        memory = int((cgroup / "memory.max").read_text())
        swap = int((cgroup / "memory.swap.max").read_text())
        print("Worker limits", quota, period, memory, swap, flush=True)
        assert 10 * quota == period and memory == 512_000_000 and swap == 0
    reference = json.loads(Path("docs/release/scale.json").read_text())
    dataset = UUID(reference["dataset"])
    scope = Scope(date(2025, 1, 1), date(2025, 12, 31), datetime(2025, 12, 31, 23, 59, tzinfo=UTC))
    factory = sessionmaker(create_database(cfg), expire_on_commit=False)
    with factory.begin() as session:
        ledger = session.get(models.DatasetGenerationRun, dataset)
        assert ledger.record_count == 100_000 and ledger.status == "ready"
        user = models.User(
            email="worker@example.invalid", display_name="QA", password_hash="invalid"
        )
        session.add(user)
        session.flush()
        role = session.scalar(select(models.Role.id).where(models.Role.code == "admin"))
        session.add(models.UserRole(user_id=user.id, role_id=role))
    codes = sorted(REGISTRY)
    with factory() as session:
        ids = enqueue(session, Actor(user.id, "admin", None), dataset, scope, codes, {})
    remaining = set(ids)
    start = monotonic()
    for _ in codes:
        job = worker_once(factory)
        assert job and job["status"] == "succeeded", job
        remaining.remove(job["run_id"])
        print(
            "Published",
            codes[ids.index(job["run_id"])],
            "peak RSS",
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            flush=True,
        )
    assert not remaining
    elapsed = monotonic() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "linux":
        peak *= 1024
    elif sys.platform != "darwin":
        raise RuntimeError("Unknown platform RSS units")
    with factory() as session:
        result = compare(session, dataset, scope.as_of, dict(zip(codes, ids, strict=True)))
    assert result["rules"] == reference["all_controls"]["rules"]
    print(
        json.dumps(
            dict(
                worker_sha256=code_hash(),
                controls=len(codes),
                seconds=elapsed,
                peak_rss_bytes=peak,
                matches=sum(v["tp"] for v in result["rules"].values()),
            )
        )
    )
    if peak >= 512_000_000:
        raise RuntimeError("Worker peak RSS exceeded the 512 MB target")


if __name__ == "__main__":
    main()
