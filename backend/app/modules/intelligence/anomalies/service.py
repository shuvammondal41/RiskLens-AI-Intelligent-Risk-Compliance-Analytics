import hashlib
import json
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, text

from app import models
from app.core.config import Settings
from app.modules.risk.controls.access import resolve_actor
from app.modules.risk.controls.engine import Scope
from app.modules.risk.controls.service import load_snapshot
from ml.policy import authorize_prediction_dates, authorize_scope, authorize_writer


def audit(session: Any, actor: Any, dataset_id: Any, action: Any, object_id: Any) -> Any:
    session.add(
        models.AuditLog(
            actor_id=actor.id,
            actor_role=actor.role,
            dataset_id=dataset_id,
            action=action,
            object_type="anomaly",
            object_id=object_id,
            request_id=uuid4(),
            outcome="success",
            safe_metadata={},
        )
    )


def bundle(session: Any, actor: Any, version_id: Any) -> Any:
    version = session.get(models.ModelVersion, version_id)
    if not version or version.status != "approved":
        raise PermissionError("An approved model version is required")
    from app.modules.model_governance.service import inference_guard

    inference_guard(session, actor, version)
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", version.artifact_key):
        raise ValueError("Invalid operator artifact key")
    from ml.features import FEATURES
    from ml.inference import inspect_manifest, load_bundle

    root = Path(Settings().ml_artifact_root).resolve() / version.artifact_key
    manifest = inspect_manifest(root, version.artifact_checksum)
    authorize_scope(actor.role, actor.department_id, manifest)
    loaded = load_bundle(root, version.artifact_checksum, version.feature_schema["algorithm"])
    if version.feature_schema.get("features") != list(FEATURES):
        raise ValueError("Registered feature schema mismatch")
    authorize_scope(actor.role, actor.department_id, loaded[0])
    return version, loaded


def get_run(session: Any, actor: Any, run_id: Any) -> Any:
    run = session.get(models.AnomalyScoringRun, run_id)
    if not run or (actor.department_id and run.department_id != actor.department_id):
        raise PermissionError("Run not accessible")
    return run


def enqueue(
    session: Any, actor: Any, dataset_id: Any, model_id: Any, invoice_ids: Any, explanations: Any
) -> Any:
    authorize_writer(actor.role)
    version, loaded = bundle(session, actor, model_id)
    dataset = session.get(models.DatasetGenerationRun, dataset_id)
    if not dataset or dataset.status != "ready":
        raise ValueError("Ready dataset required")
    effective_department = actor.department_id
    if effective_department is None and len(loaded[0]["department_ids"]) == 1:
        effective_department = UUID(loaded[0]["department_ids"][0])
    ids = sorted(set(invoice_ids))
    if not 1 <= len(ids) <= (20 if explanations else 1000):
        raise ValueError("Batch bound exceeded")
    query = select(models.Invoice.id).where(
        models.Invoice.dataset_id == dataset_id,
        models.Invoice.id.in_(ids),
        models.Invoice.invoice_date
        > datetime.fromisoformat(loaded[0]["config"]["validation_end"]).date(),
    )
    if effective_department:
        query = query.where(models.Invoice.department_id == effective_department)
    if set(session.scalars(query)) != set(ids):
        raise PermissionError("Invoices not accessible")
    config = {
        "invoice_ids": [str(i) for i in ids],
        "explanations": explanations,
        "algorithm": version.feature_schema["algorithm"],
        "manifest_checksum": version.artifact_checksum,
        "source_checksum": dataset.output_checksum,
        "feature_version": loaded[0]["version"],
    }
    fingerprint = hashlib.sha256(
        json.dumps(
            [str(dataset_id), str(model_id), str(actor.id), str(effective_department), config],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": str(actor.id)}
    )
    previous = session.scalar(
        select(models.AnomalyScoringRun).where(models.AnomalyScoringRun.fingerprint == fingerprint)
    )
    if previous:
        session.rollback()
        return previous
    pending = session.scalar(
        select(models.AnomalyScoringRun.id).where(
            models.AnomalyScoringRun.requested_by_id == actor.id,
            models.AnomalyScoringRun.status == "queued",
        )
    )
    if pending:
        raise ValueError("Only one pending scoring request per actor")
    run = models.AnomalyScoringRun(
        id=uuid4(),
        dataset_id=dataset_id,
        model_version_id=model_id,
        requested_by_id=actor.id,
        department_id=effective_department,
        fingerprint=fingerprint,
        status="queued",
        parameters=config,
        result={},
    )
    session.add(run)
    audit(session, actor, dataset_id, "anomaly.enqueue", run.id)
    session.commit()
    return run


def worker_once(factory: Any) -> Any:
    with factory() as session:
        run_id = None
        try:
            session.execute(text("SET LOCAL statement_timeout = '30000ms'"))
            run = session.scalar(
                select(models.AnomalyScoringRun)
                .where(models.AnomalyScoringRun.status == "queued")
                .order_by(models.AnomalyScoringRun.created_at, models.AnomalyScoringRun.id)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if run is None:
                return None
            run_id = run.id
            actor = resolve_actor(session, run.requested_by_id)
            authorize_writer(actor.role)
            if actor.department_id is not None and actor.department_id != run.department_id:
                raise PermissionError("Scope changed after queueing")
            version, loaded = bundle(session, actor, run.model_version_id)
            if version.artifact_checksum != run.parameters["manifest_checksum"]:
                raise ValueError("Model changed after queueing")
            dataset = session.get(models.DatasetGenerationRun, run.dataset_id)
            if (
                not dataset
                or dataset.status != "ready"
                or dataset.output_checksum != run.parameters["source_checksum"]
            ):
                raise ValueError("Source changed after queueing")
            scope = Scope(
                dataset.reporting_start,
                dataset.reporting_end,
                datetime.combine(dataset.reporting_end, datetime.max.time(), UTC),
                str(run.department_id) if run.department_id else None,
            )
            snapshot = load_snapshot(session, run.dataset_id, scope)
            from ml.features import build_features
            from ml.inference import predict

            invoices, features = build_features(snapshot.tables, loaded[0]["currency"])
            indices = {str(row["id"]): i for i, row in enumerate(invoices)}
            authorize_prediction_dates(
                [invoices[indices[i]] for i in run.parameters["invoice_ids"]],
                loaded[0]["config"]["validation_end"],
            )
            selected = features[[indices[i] for i in run.parameters["invoice_ids"]]]
            result = predict(
                loaded, run.parameters["algorithm"], selected, run.parameters["explanations"]
            )
            result["invoice_ids"] = run.parameters["invoice_ids"]
            result["review_statuses"] = [
                "pending_review" if flagged else "not_flagged" for flagged in result["flagged"]
            ]
            run.result, run.status = result, "succeeded"
            audit(session, actor, run.dataset_id, "anomaly.complete", run.id)
            session.commit()
            return {"id": str(run.id), "status": run.status}
        except Exception as exc:
            session.rollback()
            logging.getLogger(__name__).error(
                "anomaly_failed", extra={"error_type": type(exc).__name__}
            )
            if run_id is None:
                raise
            run = session.get(models.AnomalyScoringRun, run_id, with_for_update=True)
            if run and run.status == "queued":
                run.status, run.result = (
                    "failed",
                    {"error": "Scoring failed; inspect protected worker diagnostics"},
                )
                session.add(
                    models.AuditLog(
                        actor_id=None,
                        actor_role=None,
                        dataset_id=run.dataset_id,
                        action="anomaly.failed",
                        object_type="anomaly",
                        object_id=run.id,
                        request_id=uuid4(),
                        outcome="failure",
                        safe_metadata={},
                    )
                )
                session.commit()
            return {"id": str(run_id), "status": "failed"}


def main() -> Any:
    from sqlalchemy.orm import sessionmaker

    from app.core.database import create_database

    engine = create_database(Settings())
    try:
        while result := worker_once(sessionmaker(engine, expire_on_commit=False)):
            print(result)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
