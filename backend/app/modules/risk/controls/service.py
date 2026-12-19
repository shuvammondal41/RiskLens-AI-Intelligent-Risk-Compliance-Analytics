"""PostgreSQL queue and atomic worker; no request-lifetime background tasks."""

import hashlib
import json
import logging
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy import insert, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, sessionmaker

from app import models
from app.core.enums import RunStatus
from app.modules.risk.controls.engine import Scope, Snapshot, execute, exposure
from app.modules.risk.controls.registry import REGISTRY

from .access import Actor

SOURCE_TABLES = (
    "employees",
    "employee_identity_events",
    "vendors",
    "vendor_status_events",
    "vendor_bank_account_history",
    "purchase_orders",
    "purchase_order_items",
    "goods_receipts",
    "goods_receipt_items",
    "invoices",
    "invoice_items",
    "payments",
    "payment_allocations",
    "expense_claims",
    "approval_records",
)


def code_hash() -> str:
    digest = hashlib.sha256()
    for name in ("registry.py", "engine.py", "service.py"):
        digest.update(name.encode())
        digest.update(Path(__file__).with_name(name).read_bytes())
    return digest.hexdigest()


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def audit(session: Session, actor: Actor, dataset_id: UUID, action: str, object_id: UUID) -> None:
    session.add(
        models.AuditLog(
            actor_id=actor.id,
            actor_role=actor.role,
            dataset_id=dataset_id,
            action=action,
            object_type="control_execution",
            object_id=object_id,
            request_id=uuid4(),
            outcome="success",
            safe_metadata={},
        )
    )


def enqueue(
    session: Session,
    actor: Actor,
    dataset_id: UUID,
    scope: Scope,
    codes: list[str],
    overrides: dict[str, dict[str, Any]],
) -> list[str]:
    from .engine import parameters

    if actor.role not in {"admin", "analyst"}:
        raise PermissionError("Role cannot execute controls")
    if actor.department_id and scope.department_id != str(actor.department_id):
        raise PermissionError("Department outside authorized scope")
    if not codes or len(codes) != len(set(codes)) or set(codes) - REGISTRY.keys():
        raise ValueError("Select unique registered controls")
    if set(overrides) - set(codes):
        raise ValueError("Parameters for unselected control")
    dataset = session.get(models.DatasetGenerationRun, dataset_id)
    if not dataset or dataset.status != "ready":
        raise ValueError("Ready snapshot required")
    # One actor queue lock bounds concurrent submissions without introducing another job service.
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"controls-queue:{actor.id}"},
    )
    queued = session.scalars(
        select(models.ControlExecutionRun)
        .where(
            models.ControlExecutionRun.requested_by_id == actor.id,
            models.ControlExecutionRun.status == "queued",
        )
        .limit(51)
    ).all()
    if len(queued) + len(codes) > 50:
        raise ValueError("Pending control queue limit exceeded")
    run_ids = []
    for code in codes:
        policy = REGISTRY[code]
        params = parameters(code, overrides.get(code, {}))
        definition_id = uuid5(NAMESPACE_URL, f"risklens:{code}:{policy.version}")
        description = canonical(policy.payload() | {"implementation_sha256": code_hash()})
        session.execute(
            pg_insert(models.ControlDefinition)
            .values(
                id=definition_id,
                code=code,
                version=policy.version,
                name=policy.name,
                description=description,
                parameters=policy.parameters,
                severity=policy.severity,
            )
            .on_conflict_do_nothing(index_elements=["code", "version"])
        )
        definition = session.scalar(
            select(models.ControlDefinition).where(
                models.ControlDefinition.code == code,
                models.ControlDefinition.version == policy.version,
            )
        )
        if definition is None or definition.description != description:
            raise ValueError("Control implementation changed: increment definition version")
        payload = {
            "scope": {
                "start": scope.start.isoformat(),
                "end": scope.end.isoformat(),
                "as_of": scope.as_of.isoformat(),
                "department_id": scope.department_id,
            },
            "policy": params,
            "implementation_sha256": code_hash(),
            "source_checksum": dataset.output_checksum,
        }
        fingerprint = hashlib.sha256(
            canonical([str(dataset_id), code, policy.version, payload]).encode()
        ).hexdigest()
        rid = uuid4()
        session.execute(
            pg_insert(models.ControlExecutionRun)
            .values(
                id=rid,
                dataset_id=dataset_id,
                requested_by_id=actor.id,
                control_definition_id=definition.id,
                as_of=scope.as_of,
                parameters=payload,
                idempotency_key=fingerprint,
                fingerprint=fingerprint,
                status="queued",
            )
            .on_conflict_do_nothing(index_elements=["fingerprint"])
        )
        existing = session.scalar(
            select(models.ControlExecutionRun).where(
                models.ControlExecutionRun.fingerprint == fingerprint
            )
        )
        if existing is None:
            raise RuntimeError("Run publication missing")
        run_ids.append(str(existing.id))
        audit(session, actor, dataset_id, "control.enqueue", existing.id)
    session.commit()
    return run_ids


def load_snapshot(session: Session, dataset_id: UUID, scope: Scope) -> Snapshot:
    tables: dict[str, list[dict[str, Any]]] = {}
    count = 0
    for name in SOURCE_TABLES:
        table = models.Base.metadata.tables[name]
        rows = (
            session.execute(
                select(table).where(table.c.dataset_id == dataset_id).limit(2_000_001 - count)
            )
            .mappings()
            .all()
        )
        count += len(rows)
        if count > 2_000_000:
            raise ValueError("Snapshot exceeds worker memory bound")
        tables[name] = [
            {k: str(v) if isinstance(v, UUID) else v for k, v in row.items()} for row in rows
        ]
    ids = [UUID(e["user_id"]) for e in tables["employees"] if e.get("user_id")]
    users = session.execute(
        select(models.User.id, models.User.is_active).where(models.User.id.in_(ids))
    ).mappings()
    tables["users"] = [
        {k: str(v) if isinstance(v, UUID) else v for k, v in row.items()} for row in users
    ]
    return Snapshot(tables, scope)


def worker_once(factory: sessionmaker[Session]) -> dict[str, str] | None:
    """A DB lock is the lease: process death rolls back to queued; publication is atomic."""
    rid = None
    with factory() as session:
        try:
            session.execute(text("SET LOCAL statement_timeout = '30000ms'"))
            job = session.scalar(
                select(models.ControlExecutionRun)
                .where(models.ControlExecutionRun.status == "queued")
                .order_by(models.ControlExecutionRun.created_at, models.ControlExecutionRun.id)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if job is None:
                return None
            rid = job.id
            from .access import resolve_actor

            actor = resolve_actor(session, job.requested_by_id)
            if actor.role not in {"admin", "analyst"}:
                raise PermissionError("Execution authority revoked")
            p = job.parameters
            if actor.department_id and p["scope"]["department_id"] != str(actor.department_id):
                raise PermissionError("Execution scope revoked")
            if p["implementation_sha256"] != code_hash():
                raise ValueError("Queued implementation version unavailable")
            job.status, job.started_at = RunStatus.RUNNING, datetime.now(UTC)
            sc = p["scope"]
            scope = Scope(
                date.fromisoformat(sc["start"]),
                date.fromisoformat(sc["end"]),
                datetime.fromisoformat(sc["as_of"]),
                sc["department_id"],
            )
            snapshot = load_snapshot(session, job.dataset_id, scope)
            definition = session.get(models.ControlDefinition, job.control_definition_id)
            if definition is None:
                raise RuntimeError("Control definition unavailable")
            result = execute(snapshot, [definition.code], {definition.code: p["policy"]})[0]
            rows = []
            targets = {
                "vendors": "vendor_id",
                "purchase_orders": "purchase_order_id",
                "invoices": "invoice_id",
                "payments": "payment_id",
                "expense_claims": "expense_claim_id",
            }
            for item in result.exceptions:
                rows.append(
                    {
                        **dict.fromkeys(targets.values()),
                        "id": uuid4(),
                        "dataset_id": job.dataset_id,
                        "run_id": rid,
                        targets[item["target_table"]]: UUID(item["target_id"]),
                        "result_key": item["result_key"],
                        "severity": item["severity"],
                        "description": definition.name,
                        "evidence": item,
                    }
                )
            # All dictionaries share a shape so executemany preserves the correct target column.
            for offset in range(0, len(rows), 5000):
                session.execute(insert(models.ControlViolation), rows[offset : offset + 5000])
            job.summary = {
                "records_processed": result.records_processed,
                "exception_count": len(result.exceptions),
                "duration_seconds": result.duration_seconds,
                "not_evaluated": result.not_evaluated,
                "exposure": exposure(snapshot, [result]),
            }
            job.status, job.completed_at = RunStatus.SUCCEEDED, datetime.now(UTC)
            audit(session, actor, job.dataset_id, "control.complete", rid)
            session.commit()
            return {"run_id": str(rid), "status": "succeeded"}
        except Exception as exc:
            logging.getLogger(__name__).error(
                "control_execution_failed",
                extra={"run_id": str(rid), "error_type": type(exc).__name__},
            )
            session.rollback()
            if rid is None:
                raise
            job = session.get(models.ControlExecutionRun, rid, with_for_update=True)
            if job is None:
                raise RuntimeError("Failed run disappeared") from exc
            if job.status == "queued":
                job.status, job.started_at = RunStatus.FAILED, datetime.now(UTC)
                job.completed_at = job.started_at
                job.summary = {"error": "Execution failed; inspect protected worker diagnostics"}
                session.add(
                    models.AuditLog(
                        actor_id=None,
                        actor_role=None,
                        dataset_id=job.dataset_id,
                        action="control.failed",
                        object_type="control_execution",
                        object_id=rid,
                        request_id=uuid4(),
                        outcome="failure",
                        safe_metadata={},
                    )
                )
                session.commit()
            return {"run_id": str(rid), "status": "failed"}
