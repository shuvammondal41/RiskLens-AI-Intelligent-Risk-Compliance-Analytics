"""Owner-bound jobs. Render a single committed view, reauthorize every release."""

import hashlib
import logging
import re
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.enums import AccessRole, AuditOutcome
from app.modules.findings.models import AuditEngagement
from app.modules.findings.workflow.service import visible_engagements
from app.modules.identity.permissions import authorize_route
from app.modules.reporting.downloads import extract, report_sections
from app.modules.reporting.executive import visible_datasets
from app.modules.reporting.files import csv_bytes
from app.modules.reporting.models import ReportSnapshot as Job
from app.modules.risk.controls.access import Actor, resolve_actor
from app.modules.system.models import AuditLog, DatasetGenerationRun


class SnapshotRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: UUID
    kind: Literal[
        "audit",
        "transactions",
        "control_results",
        "control_violations",
        "risks",
        "audit_findings",
        "remediation_actions",
        "model_evaluations",
        "data_quality",
    ]
    engagement_id: UUID | None = None
    offset: int = Field(default=0, ge=0, le=10_000_000)

    @model_validator(mode="after")
    def validate_target(self) -> "SnapshotRequest":
        if (self.kind == "audit") != bool(self.engagement_id) or (
            self.engagement_id and self.offset
        ):
            raise ValueError("Audit requires an engagement and no offset")
        return self


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def markdown(title: str, sections: list[tuple[str, str]]) -> bytes:
    # Escape untrusted headings and body text, including CommonMark link and HTML delimiters.
    def literal(value: str) -> str:
        return re.sub(r"([^\w ])", r"\\\1", " ".join(value.split()))

    lines = ["# " + literal(title)]
    for name, body in sections:
        lines.extend(["## " + literal(name), literal(body)])
    return ("\n\n".join(lines) + "\n").encode()


def scope(session: Session, actor: Actor, body: SnapshotRequest) -> dict[str, Any]:
    if not session.scalar(
        visible_datasets(actor).where(DatasetGenerationRun.id == body.dataset_id)
    ):
        raise HTTPException(404, "Report unavailable")
    if body.engagement_id and not session.scalar(
        visible_engagements(actor).where(
            AuditEngagement.id == body.engagement_id, AuditEngagement.dataset_id == body.dataset_id
        )
    ):
        raise HTTPException(404, "Report unavailable")
    return dict(
        request=body.model_dump(mode="json"), role=actor.role, department=str(actor.department_id)
    )


def queue(session: Session, actor: Actor, body: SnapshotRequest, key: str, request_id: UUID) -> Job:
    payload = scope(session, actor, body)
    key_hash = digest(key.encode())
    session.execute(text("SELECT pg_advisory_xact_lock(:owner)"), {"owner": actor.id.int % (2**63)})
    prior = session.scalar(select(Job).where(Job.actor_id == actor.id, Job.key_hash == key_hash))
    if prior:
        if prior.payload != payload:
            raise HTTPException(409, "Idempotency key reused with different request")
        return prior
    recent = session.scalar(
        select(func.count())
        .select_from(Job)
        .where(Job.actor_id == actor.id, Job.created_at >= datetime.now(UTC) - timedelta(hours=1))
    )
    if recent and recent >= 12:
        raise HTTPException(429, "Hourly snapshot limit reached")
    job = Job(
        actor_id=actor.id,
        dataset_id=body.dataset_id,
        request_id=request_id,
        key_hash=key_hash,
        payload=payload,
        status="queued",
    )
    session.add(job)
    session.flush()
    return job


def render(session: Session, actor: Actor, job: Job) -> bytes:
    body = SnapshotRequest.model_validate(job.payload["request"])
    if (
        job.actor_id != actor.id
        or job.dataset_id != body.dataset_id
        or scope(session, actor, body) != job.payload
    ):
        raise HTTPException(404, "Report unavailable")
    if body.engagement_id:
        data = markdown(*report_sections(session, actor, body.engagement_id))
    else:
        data = csv_bytes(*extract(session, actor, body.dataset_id, body.kind, body.offset))
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(413, "Snapshot exceeds 8 MiB")
    return data


def process(factory: sessionmaker[Session], report_id: UUID) -> None:
    with factory.begin() as session:
        session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
        job = session.scalar(
            select(Job)
            .where(Job.id == report_id, Job.status == "queued")
            .with_for_update(skip_locked=True)
        )
        if not job:
            return
        try:
            with session.begin_nested():
                actor = resolve_actor(session, job.actor_id)
                authorize_route(actor.role, "POST", "/api/v1/reports")
                content = render(session, actor, job)
            job.content, job.checksum, job.status = content, digest(content), "ready"
        except (HTTPException, PermissionError):
            job.status = "failed"
        except Exception as exc:
            # Keep database/driver text out of logs. Mark the job failed, never serve partial data.
            logging.getLogger(__name__).error("Snapshot failure %s %s", job.id, type(exc).__name__)
            job.status = "failed"
        session.add(
            AuditLog(
                actor_id=job.actor_id,
                actor_role=AccessRole(job.payload["role"]),
                action="reports.render",
                object_id=job.id,
                object_type="report",
                dataset_id=job.dataset_id,
                request_id=job.request_id,
                safe_metadata={"status": job.status},
                outcome=AuditOutcome.SUCCESS if job.status == "ready" else AuditOutcome.FAILURE,
            )
        )


def owned(session: Session, actor: Actor, report_id: UUID) -> Job:
    job = session.scalar(select(Job).where(Job.id == report_id, Job.actor_id == actor.id))
    if (
        not job
        or scope(session, actor, SnapshotRequest.model_validate(job.payload["request"]))
        != job.payload
    ):
        raise HTTPException(404, "Report unavailable")
    return job


def describe(job: Job) -> dict[str, Any]:
    return dict(
        job_id=job.id,
        status=job.status,
        status_url=f"/api/v1/reports/{job.id}",
        source=job.payload["request"],
        created_at=job.created_at,
        updated_at=job.updated_at,
        sha256=job.checksum,
        request_id=job.request_id,
    )
