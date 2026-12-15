import asyncio
from typing import Any, Literal, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app import models
from app.core.database import get_session
from app.modules.risk.controls.access import Actor, principal
from rag.parsing import MAX_BYTES, parse
from rag.providers import ProviderError

from . import service

router = APIRouter(prefix="/api/v1/copilot", tags=["Compliance Copilot"])
ACTOR = Depends(principal)
SESSION = Depends(get_session)
RoleCode = Literal["admin", "analyst", "auditor"]
UPLOAD_ROLES = Query(default=["admin"], min_length=1, max_length=3)
Task = Literal[
    "policy_qa",
    "summarization",
    "comparison",
    "gap_analysis",
    "draft_finding",
    "control_recommendation",
    "mitigation_suggestion",
]


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    question: str = Field(min_length=1, max_length=2000)
    task: Task = "policy_qa"
    facts: str = Field(default="", max_length=2000)
    document_ids: list[UUID] = Field(default_factory=list, max_length=10)
    category: str | None = Field(default=None, max_length=80, pattern=r"^[a-z][a-z0-9_-]*$")
    document_key: str | None = Field(default=None, max_length=160, pattern=r"^[a-zA-Z0-9_.-]+$")
    version: int | None = Field(default=None, ge=1)
    conversation_id: UUID | None = None
    allow_external: StrictBool = False

    @model_validator(mode="after")
    def unique_ids(self) -> "Question":
        if len(set(self.document_ids)) != len(self.document_ids):
            raise ValueError("Unique document IDs required")
        return self


class IndexRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    use_external: StrictBool = False


class AccessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    roles: list[RoleCode] = Field(min_length=1, max_length=3)


def fail(session: Session, error: Exception) -> NoReturn:
    session.rollback()
    if isinstance(error, PermissionError):
        raise HTTPException(403, "Copilot access denied") from error
    if isinstance(error, ProviderError):
        raise HTTPException(503, "AI provider unavailable; no answer generated") from error
    if isinstance(error, IntegrityError):
        raise HTTPException(409, "Document/version or index already exists") from error
    raise HTTPException(422, "Invalid, unsafe, or unavailable copilot context") from error


def writer(actor: Actor) -> None:
    if actor.role != "admin":
        raise HTTPException(403, "Administrator required")


@router.post(
    "/documents",
    status_code=201,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/pdf": {"schema": {"type": "string", "format": "binary"}},
                "text/plain": {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
async def upload(
    request: Request,
    filename: str = Query(min_length=1, max_length=160),
    document_key: str = Query(min_length=1, max_length=160, pattern=r"^[a-zA-Z0-9_.-]+$"),
    title: str = Query(min_length=1, max_length=200),
    version: int = Query(ge=1),
    roles: list[RoleCode] = UPLOAD_ROLES,
    category: str = Query(
        default="procurement", min_length=1, max_length=80, pattern=r"^[a-z][a-z0-9_-]*$"
    ),
    department_id: UUID | None = None,
    sensitivity: Literal["synthetic", "internal", "restricted"] = "internal",
    external_allowed: bool = False,
    actor: Actor = ACTOR,
    session: Session = SESSION,
) -> Any:
    writer(actor)
    await run_in_threadpool(service.budget, session, request, actor, "upload")
    data = bytearray()
    try:
        async with asyncio.timeout(15):
            async for chunk in request.stream():
                if len(data) + len(chunk) > MAX_BYTES:
                    raise HTTPException(413, "Document exceeds 5 MiB")
                data.extend(chunk)
        parsed = await run_in_threadpool(
            parse, bytes(data), filename, request.headers.get("content-type", "")
        )
        session.expire_all()
        actor = await run_in_threadpool(principal, request, session)
        writer(actor)
        doc = await run_in_threadpool(
            service.upload,
            session,
            request,
            actor,
            bytes(data),
            parsed,
            filename,
            {
                "document_key": document_key,
                "version": version,
                "title": title,
                "roles": roles,
                "category": category,
                "department_id": department_id,
                "sensitivity": sensitivity,
                "external_allowed": external_allowed,
            },
        )
        return {
            "id": doc.id,
            "status": doc.status,
            "checksum": doc.content_checksum,
            "security_flags": doc.ingestion_metadata["security_flags"]
            if doc.ingestion_metadata
            else [],
        }
    except TimeoutError as exc:
        raise HTTPException(408, "Upload exceeded 15 seconds") from exc
    except (ValueError, PermissionError, IntegrityError) as exc:
        fail(session, exc)


@router.get("/documents")
def documents(
    actor: Actor = ACTOR,
    session: Session = SESSION,
    category: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
) -> Any:
    query = service.permitted(actor, draft=True)
    if category:
        query = query.where(models.ComplianceDocument.category == category)
    rows = session.scalars(
        query.order_by(
            models.ComplianceDocument.document_key,
            models.ComplianceDocument.version,
            models.ComplianceDocument.id,
        )
        .offset(offset)
        .limit(limit)
    )
    return [
        {
            "id": doc.id,
            "document_key": doc.document_key,
            "version": doc.version,
            "title": doc.title,
            "status": doc.status,
            "category": doc.category,
            "sensitivity": doc.sensitivity,
            "external_allowed": doc.external_allowed,
            "checksum": doc.content_checksum,
        }
        for doc in rows
    ]


@router.post("/documents/{document_id}/index")
def index(
    document_id: UUID,
    body: IndexRequest,
    request: Request,
    actor: Actor = ACTOR,
    session: Session = SESSION,
) -> Any:
    writer(actor)
    service.budget(session, request, actor, "index")
    session.expire_all()
    actor = principal(request, session)
    try:
        return service.index(session, request, actor, document_id, body.use_external)
    except (ValueError, PermissionError, IntegrityError, ProviderError) as exc:
        fail(session, exc)


@router.put("/documents/{document_id}/access")
def access(
    document_id: UUID,
    body: AccessRequest,
    request: Request,
    actor: Actor = ACTOR,
    session: Session = SESSION,
) -> Any:
    writer(actor)
    try:
        service.change_access(session, request, actor, document_id, body.roles)
        return {"document_id": document_id, "roles": body.roles}
    except (ValueError, PermissionError, IntegrityError) as exc:
        fail(session, exc)


@router.get("/documents/{document_id}/source")
def source(document_id: UUID, actor: Actor = ACTOR, session: Session = SESSION) -> Any:
    doc = service.document(session, actor, document_id, draft=True)
    roles = session.scalars(
        select(models.Role.code)
        .join(models.DocumentRoleAccess, models.DocumentRoleAccess.role_id == models.Role.id)
        .where(models.DocumentRoleAccess.document_id == doc.id)
        .order_by(models.Role.code)
    ).all()
    return {
        "document_id": doc.id,
        "title": doc.title,
        "version": doc.version,
        "checksum": doc.content_checksum,
        "media_type": doc.media_type,
        "pages": doc.ingestion_metadata["pages"] if doc.ingestion_metadata else [],
        "roles": [str(role) for role in roles],
    }


@router.get("/sources/{chunk_id}")
def chunk_source(chunk_id: UUID, actor: Actor = ACTOR, session: Session = SESSION) -> Any:
    row = session.scalar(
        select(models.DocumentChunk)
        .join(models.ComplianceDocument)
        .where(
            models.DocumentChunk.id == chunk_id,
            models.ComplianceDocument.id.in_(
                service.permitted(actor).with_only_columns(models.ComplianceDocument.id)
            ),
        )
    )
    if row is None:
        raise HTTPException(404, "Source not found")
    return {
        "chunk_id": row.id,
        "document_id": row.document_id,
        "page": row.page_number,
        "section": row.section,
        "char_start": row.char_start,
        "char_end": row.char_end,
        "excerpt": row.content,
        "checksum": row.content_checksum,
    }


@router.post("/questions")
def question(
    body: Question, request: Request, actor: Actor = ACTOR, session: Session = SESSION
) -> Any:
    service.budget(session, request, actor, "question")
    session.expire_all()
    actor = principal(request, session)
    try:
        return service.ask(session, request, actor, body)
    except (ValueError, PermissionError, IntegrityError, ProviderError) as exc:
        fail(session, exc)


@router.get("/conversations")
def conversations(
    actor: Actor = ACTOR,
    session: Session = SESSION,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
) -> Any:
    rows = session.scalars(
        select(models.CopilotConversation)
        .where(models.CopilotConversation.owner_id == actor.id)
        .order_by(models.CopilotConversation.created_at.desc(), models.CopilotConversation.id)
        .offset(offset)
        .limit(limit)
    )
    return [{"id": row.id, "created_at": row.created_at} for row in rows]


@router.get("/conversations/{conversation_id}")
def history(
    conversation_id: UUID,
    actor: Actor = ACTOR,
    session: Session = SESSION,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=10000),
) -> Any:
    return service.history(session, actor, conversation_id, offset, limit)
