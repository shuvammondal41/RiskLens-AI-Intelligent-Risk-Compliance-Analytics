"""Trusted local operator workflow: register research artifacts, then independent approval."""

import argparse
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import models
from app.core.config import Settings
from app.core.database import create_database
from app.core.enums import ModelStatus
from app.modules.risk.controls.access import resolve_actor
from ml.inference import inspect_manifest
from ml.policy import authorize_reviewer, authorize_scope, authorize_writer

from .service import audit


def main() -> Any:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["register", "approve", "retire"])
    parser.add_argument("--actor", type=UUID, required=True)
    parser.add_argument("--key")
    parser.add_argument("--algorithm", choices=["baseline", "isolation_forest", "lof", "xgboost"])
    parser.add_argument("--version", type=UUID)
    parser.add_argument("--confirm-sha256", required=True)
    args = parser.parse_args()
    settings = Settings()
    engine = create_database(settings)
    try:
        with Session(engine) as session:
            actor = resolve_actor(session, args.actor)
            if args.action == "register":
                authorize_writer(actor.role)
                if not args.key or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", args.key):
                    raise ValueError("Operator artifact key required")
                root = Path(settings.ml_artifact_root).resolve() / args.key
                manifest = inspect_manifest(root, args.confirm_sha256)
                authorize_scope(actor.role, actor.department_id, manifest)
                if args.algorithm not in manifest["models"]:
                    raise ValueError("Algorithm was not trained")
                report = json.loads((root / "evaluation.json").read_text())
                if report["manifest_sha256"] != args.confirm_sha256 or not report["models"][
                    args.algorithm
                ].get("test"):
                    raise ValueError("Evaluation does not match artifact")
                if report["models"][args.algorithm].get("explanation_status"):
                    raise ValueError("Required explanations have not been verified")
                dataset_id = UUID(manifest["dataset_id"])
                dataset = session.get(models.DatasetGenerationRun, dataset_id)
                if (
                    not dataset
                    or dataset.status != "ready"
                    or dataset.output_checksum
                    != report["dataset_metadata"]["export"].get("operational_checksum")
                ):
                    raise ValueError("Training snapshot must be loaded and ready")
                session.execute(
                    text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                    {"key": f"model:{args.algorithm}"},
                )
                registry = session.scalar(
                    select(models.ModelRegistry).where(models.ModelRegistry.name == args.algorithm)
                )
                if registry is None:
                    registry = models.ModelRegistry(
                        id=uuid4(),
                        name=args.algorithm,
                        description="Synthetic invoice anomaly research; never confirmed fraud",
                    )
                    session.add(registry)
                    session.flush()
                number = (
                    session.scalar(
                        select(func.max(models.ModelVersion.version)).where(
                            models.ModelVersion.model_id == registry.id
                        )
                    )
                    or 0
                )
                version: models.ModelVersion | None = models.ModelVersion(
                    id=uuid4(),
                    model_id=registry.id,
                    version=number + 1,
                    training_dataset_id=dataset_id,
                    submitted_by_id=actor.id,
                    approved_by_id=None,
                    approved_at=None,
                    status=ModelStatus.REGISTERED,
                    artifact_key=args.key,
                    artifact_checksum=args.confirm_sha256,
                    feature_schema={
                        "algorithm": args.algorithm,
                        "features": manifest["features"],
                        "department_ids": manifest["department_ids"],
                        "evaluation_sha256": hashlib.sha256(
                            (root / "evaluation.json").read_bytes()
                        ).hexdigest(),
                    },
                    mlflow_run_id=report["mlflow"].get("run_id")
                    if isinstance(report["mlflow"], dict)
                    else None,
                )
                session.add(version)
                session.flush()
                session.add(
                    models.ModelEvaluation(
                        model_version_id=version.id,
                        dataset_id=dataset_id,
                        split_checksum=report["split_sha256"],
                        metrics={
                            "model": report["models"][args.algorithm],
                            "splits": report["splits"],
                            "source_checksum": report["source_checksum"],
                            "limitations": (
                                "Synthetic recipe references only; "
                                "event-time replay, not confirmed fraud"
                            ),
                        },
                        evaluated_by_id=actor.id,
                        evaluated_at=datetime.now(UTC),
                        status="warning",
                    )
                )
            else:
                version = session.get(models.ModelVersion, args.version, with_for_update=True)
                if not version or version.artifact_checksum != args.confirm_sha256:
                    raise ValueError("Version and checksum confirmation required")
                authorize_reviewer(actor.role, actor.id, version.submitted_by_id)
                root = Path(settings.ml_artifact_root).resolve() / version.artifact_key
                manifest = inspect_manifest(root, args.confirm_sha256)
                authorize_scope(actor.role, actor.department_id, manifest)
                if (
                    hashlib.sha256((root / "evaluation.json").read_bytes()).hexdigest()
                    != version.feature_schema["evaluation_sha256"]
                ):
                    raise ValueError("Evaluation changed since registration")
                if args.action == "approve":
                    if version.status != "registered":
                        raise ValueError("Only registered versions can be approved")
                    version.status, version.approved_by_id, version.approved_at = (
                        ModelStatus.APPROVED,
                        actor.id,
                        datetime.now(UTC),
                    )
                else:
                    version.status = ModelStatus.RETIRED
            audit(session, actor, version.training_dataset_id, f"model.{args.action}", version.id)
            session.commit()
            print(json.dumps({"model_version_id": str(version.id), "status": str(version.status)}))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
