import hashlib
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException, Request
from sqlalchemy import Select, delete, exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import models
from app.core.config import Settings
from app.core.enums import DocumentStatus
from app.modules.identity.crypto import pseudonym
from app.modules.identity.service import signing_key
from app.modules.risk.controls.access import Actor
from rag import chunking
from rag.answers import answer
from rag.parsing import PARSER_VERSION, Page, Parsed
from rag.providers import Provider
from rag.retrieval import OFFLINE_PROFILE, RANK_PROFILE, Evidence, embed, rank
from rag.security import Access, external_allowed, flags


def audit(
    session: Session,
    request: Request,
    action: str,
    object_id: UUID,
    actor: Actor,
    metadata: dict[str, Any] | None = None,
) -> None:
    session.add(
        models.AuditLog(
            actor_id=actor.id,
            actor_role=actor.role,
            action=action,
            object_type="copilot_turn" if action == "copilot.question" else "compliance_document",
            object_id=object_id,
            request_id=UUID(request.state.request_id),
            outcome="success",
            safe_metadata=metadata or {},
        )
    )


def provider(config: Settings) -> Provider | None:
    key = config.openai_api_key if config.rag_provider == "openai" else config.gemini_api_key
    if (
        config.rag_provider == "offline"
        or not config.rag_allow_external
        or key is None
        or not key.get_secret_value()
    ):
        return None
    return Provider(
        config.rag_provider,
        key.get_secret_value(),
        config.rag_embedding_model,
        config.rag_generation_model,
        config.rag_embedding_dimensions,
    )


def permitted(actor: Actor, draft: bool = False) -> Select[tuple[models.ComplianceDocument]]:
    # The ACL predicate is applied to documents BEFORE chunk/vector ranking or source loading.
    grant = exists(
        select(models.DocumentRoleAccess.id)
        .join(models.Role)
        .where(
            models.DocumentRoleAccess.document_id == models.ComplianceDocument.id,
            models.Role.code == actor.role,
        )
    )
    query = select(models.ComplianceDocument).where(
        models.ComplianceDocument.ingestion_version == 1, grant
    )
    if actor.role != "admin":
        query = query.where(
            (models.ComplianceDocument.department_id.is_(None))
            | (models.ComplianceDocument.department_id == actor.department_id)
        )
    if not (draft and actor.role == "admin"):
        query = query.where(models.ComplianceDocument.status == DocumentStatus.PUBLISHED)
    return query


def document(
    session: Session, actor: Actor, did: UUID, draft: bool = False, lock: bool = False
) -> models.ComplianceDocument:
    query = permitted(actor, draft).where(models.ComplianceDocument.id == did)
    if lock:
        query = query.with_for_update(of=models.ComplianceDocument)
    row = session.scalar(query)
    if row is None:
        raise HTTPException(404, "Document not found")
    return row


def budget(session: Session, request: Request, actor: Actor, operation: str) -> None:
    period, maximum = (60, 10) if operation == "question" else (3600, 20)
    now = datetime.now(UTC)
    window = int(now.timestamp()) // period
    key = pseudonym(
        signing_key(request.app.state.settings), f"copilot:{operation}:{actor.id}:{window}"
    )
    attempts = session.scalar(
        insert(models.LoginBucket)
        .values(bucket_key=key, attempts=1, expires_at=now + timedelta(seconds=period))
        .on_conflict_do_update(
            index_elements=[models.LoginBucket.bucket_key],
            set_={"attempts": models.LoginBucket.attempts + 1, "updated_at": now},
        )
        .returning(models.LoginBucket.attempts)
    )
    session.commit()
    if attempts is None or attempts > maximum:
        raise HTTPException(
            429, "Copilot request limit exceeded", headers={"Retry-After": str(period)}
        )


def upload(
    session: Session,
    request: Request,
    actor: Actor,
    data: bytes,
    parsed: Parsed,
    filename: str,
    metadata: dict[str, Any],
) -> models.ComplianceDocument:
    department = metadata["department_id"]
    if department is not None and session.get(models.Department, department) is None:
        raise ValueError("Known department required")
    role_codes = set(metadata["roles"])
    if "admin" not in role_codes:
        raise ValueError("Document management must retain an explicit administrator grant")
    roles = list(session.scalars(select(models.Role).where(models.Role.code.in_(role_codes))))
    if len(roles) != len(role_codes):
        raise ValueError("Known roles required")
    if metadata["external_allowed"] and metadata["sensitivity"] == "restricted":
        raise ValueError("Restricted documents cannot leave the server")
    doc = models.ComplianceDocument(
        id=uuid4(),
        document_key=metadata["document_key"],
        version=metadata["version"],
        title=metadata["title"],
        source_reference="uploaded-original-synthetic-or-approved-policy",
        content_checksum=parsed.checksum,
        content=parsed.text,
        status=DocumentStatus.DRAFT,
        uploaded_by_id=actor.id,
        department_id=department,
        filename=filename,
        media_type=parsed.media_type,
        original_bytes=data,
        category=metadata["category"],
        sensitivity=metadata["sensitivity"],
        external_allowed=metadata["external_allowed"],
        ingestion_version=1,
        ingestion_metadata={
            "parser_version": PARSER_VERSION,
            "pages": [{"number": p.number, "text": p.text} for p in parsed.pages],
            "security_flags": flags(parsed.text),
            "text_characters": len(parsed.text),
            "empty_pages": [p.number for p in parsed.pages if not p.text.strip()],
        },
    )
    session.add(doc)
    session.flush()
    for role in roles:
        session.add(models.DocumentRoleAccess(document_id=doc.id, role_id=role.id))
    audit(
        session,
        request,
        "copilot.document_uploaded",
        doc.id,
        actor,
        metadata={"security_flags": flags(parsed.text), "file_sha256": parsed.checksum},
    )
    session.commit()
    return doc


def index(
    session: Session, request: Request, actor: Actor, did: UUID, use_external: bool
) -> dict[str, Any]:
    doc = document(session, actor, did, draft=True, lock=True)
    info = doc.ingestion_metadata
    if info is None or info.get("security_flags") or flags(doc.content):
        raise ValueError("Document requires security review; upload a corrected version")
    if (
        doc.original_bytes is None
        or hashlib.sha256(doc.original_bytes).hexdigest() != doc.content_checksum
    ):
        raise ValueError("Source integrity check failed")
    pending: list[models.DocumentChunk] = []
    current = list(
        session.scalars(
            select(models.DocumentChunk)
            .where(models.DocumentChunk.document_id == did)
            .order_by(models.DocumentChunk.chunk_index)
        )
    )
    if not current:
        pages = tuple(Page(p["number"], p["text"]) for p in info["pages"])
        for part in chunking.chunk(pages):
            vector = embed(part.text)
            if not any(vector):
                raise ValueError("Document chunk has no searchable terms")
            row = models.DocumentChunk(
                id=uuid4(),
                document_id=did,
                chunk_index=part.index,
                page_number=part.page,
                section=part.section,
                char_start=part.start,
                char_end=part.end,
                content=part.text,
                content_checksum=part.checksum,
                chunker_version=chunking.VERSION,
                embedding_model=OFFLINE_PROFILE,
                embedding_dimensions=256,
                embedding=vector,
            )
            session.add(row)
            current.append(row)
        session.flush()
    external = provider(request.app.state.settings) if use_external else None
    if use_external:
        if external is None:
            raise ValueError(
                "External indexing unavailable; enable a provider explicitly or us"
                "e offline indexing"
            )
        access = Access(
            frozenset(),
            str(doc.department_id) if doc.department_id else None,
            doc.sensitivity or "restricted",
            doc.external_allowed,
        )
        if not external_allowed(access, doc.content):
            raise PermissionError("Document is not approved for external processing")
        existing = set(
            session.scalars(
                select(models.CopilotEmbedding.chunk_id).where(
                    models.CopilotEmbedding.chunk_id.in_([c.id for c in current]),
                    models.CopilotEmbedding.profile == external.profile,
                )
            )
        )
        pending = [c for c in current if c.id not in existing]
        for offset in range(0, len(pending), 32):
            batch = pending[offset : offset + 32]
            vectors = external.embed([c.content for c in batch])
            for row, vector in zip(batch, vectors, strict=True):
                session.add(
                    models.CopilotEmbedding(
                        chunk_id=row.id,
                        profile=external.profile,
                        embedding_dimensions=external.dimensions,
                        embedding=vector,
                    )
                )
    doc.status = DocumentStatus.PUBLISHED
    audit(
        session,
        request,
        "copilot.document_indexed",
        did,
        actor,
        metadata={
            "chunks": len(current),
            "profile": external.profile if external else OFFLINE_PROFILE,
        },
    )
    session.commit()
    return {
        "document_id": did,
        "chunks": len(current),
        "profile": external.profile if external else OFFLINE_PROFILE,
        "external_called": bool(use_external and pending),
        "status": "published",
    }


def change_access(
    session: Session, request: Request, actor: Actor, did: UUID, codes: Sequence[str]
) -> None:
    document(session, actor, did, draft=True, lock=True)
    if "admin" not in codes or len(codes) != len(set(codes)):
        raise ValueError("Administrator grant required")
    roles = list(session.scalars(select(models.Role).where(models.Role.code.in_(codes))))
    if len(roles) != len(set(codes)):
        raise ValueError("Known unique roles required")
    session.execute(
        delete(models.DocumentRoleAccess).where(models.DocumentRoleAccess.document_id == did)
    )
    for role in roles:
        session.add(models.DocumentRoleAccess(document_id=did, role_id=role.id))
    audit(
        session, request, "copilot.document_access_changed", did, actor, metadata={"roles": codes}
    )
    session.commit()


def candidates(
    session: Session,
    actor: Actor,
    ids: list[UUID],
    category: str | None,
    external: Provider | None,
    question: str,
    summary: bool,
    document_key: str | None = None,
    version: int | None = None,
) -> tuple[list[Evidence], bool]:
    query = permitted(actor)
    if ids:
        query = query.where(models.ComplianceDocument.id.in_(ids))
    if category:
        query = query.where(models.ComplianceDocument.category == category)
    if document_key:
        query = query.where(models.ComplianceDocument.document_key == document_key)
    if version is not None:
        query = query.where(models.ComplianceDocument.version == version)
    # Hold source locks through outbound processing and publication. ACL writers take FOR UPDATE.
    docs = list(
        session.scalars(
            query.order_by(models.ComplianceDocument.id).limit(101).with_for_update(read=True)
        )
    )
    if len(docs) > 100:
        raise ValueError("Narrow document filters; retrieval exceeds 100 documents")
    allowed = {doc.id: doc for doc in docs}
    if ids and set(ids) != set(allowed):
        raise HTTPException(404, "Requested documents unavailable")
    if not docs:
        return [], False
    chunks_query = select(models.DocumentChunk).where(models.DocumentChunk.document_id.in_(allowed))
    scored: list[tuple[models.DocumentChunk, float]]
    if external:
        for doc in docs:
            access = Access(
                frozenset(),
                str(doc.department_id) if doc.department_id else None,
                doc.sensitivity or "restricted",
                doc.external_allowed,
            )
            if not external_allowed(access, doc.content):
                raise PermissionError("Selected sources are not approved for external processing")
        query_vector = external.embed([question], query=True)[0]
        distance = models.CopilotEmbedding.embedding.cosine_distance(query_vector)
        # ACL-eligible IDs constrain exact vector ranking before candidates are fetched.
        vector_rows = session.execute(
            chunks_query.join(models.CopilotEmbedding)
            .where(
                models.CopilotEmbedding.profile == external.profile,
                models.CopilotEmbedding.embedding_dimensions == external.dimensions,
            )
            .add_columns(distance.label("distance"))
            .order_by(distance, models.DocumentChunk.id)
            .limit(60)
        ).all()
        scored = [(row[0], max(0.0, 1.0 - float(row[1]))) for row in vector_rows]
    else:
        plain_rows = list(
            session.scalars(
                chunks_query.order_by(
                    models.DocumentChunk.document_id, models.DocumentChunk.chunk_index
                ).limit(1001)
            )
        )
        if len(plain_rows) > 1000:
            raise ValueError("Narrow filters; offline retrieval exceeds 1000 chunks")
        scored = [(row, 0.0) for row in plain_rows]
    evidence = [
        Evidence(
            str(row.id),
            str(row.document_id),
            allowed[row.document_id].title,
            allowed[row.document_id].version,
            row.page_number or 1,
            row.section,
            row.content,
            row.content_checksum,
            score,
        )
        for row, score in scored
    ]
    if external:
        # Exact cosine ranking precedes relevance filtering and source diversity.
        evidence = [item for item in evidence if item.score >= 0.25]
        diverse = []
        seen = set()
        for item in evidence:
            if item.document_id not in seen:
                diverse.append(item)
                seen.add(item.document_id)
        return (diverse + [item for item in evidence if item not in diverse])[:6], True
    return rank(question, evidence, summary=summary), False


def conversation(session: Session, actor: Actor, cid: UUID) -> models.CopilotConversation:
    row = session.scalar(
        select(models.CopilotConversation)
        .where(
            models.CopilotConversation.id == cid, models.CopilotConversation.owner_id == actor.id
        )
        .with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Conversation not found")
    return row


def ask(session: Session, request: Request, actor: Actor, body: Any) -> dict[str, Any]:
    if flags(body.question + "\n" + body.facts):
        raise ValueError("Potential sensitive input or instruction attack blocked")
    external = provider(request.app.state.settings) if body.allow_external else None
    if body.allow_external and external is None:
        raise ValueError("External provider unavailable; request offline retrieval explicitly")
    if body.task in {"summarization", "comparison"} and not body.document_ids:
        raise ValueError("Select documents for summarization/comparison")
    if body.task == "comparison" and len(body.document_ids) != 2:
        raise ValueError("Comparison requires exactly two distinct documents")
    thread = (
        conversation(session, actor, body.conversation_id)
        if body.conversation_id
        else models.CopilotConversation(id=uuid4(), owner_id=actor.id)
    )
    ctx, _embedded = candidates(
        session,
        actor,
        body.document_ids,
        body.category,
        external,
        body.question,
        body.task == "summarization",
        body.document_key,
        body.version,
    )
    response = answer(body.question, body.task, ctx, external, body.facts)
    response["retrieval_profile"] = external.profile if external else RANK_PROFILE
    response["generation_model"] = external.generation_model if external else None
    if body.conversation_id is None:
        session.add(thread)
        session.flush()
    turn = models.CopilotTurn(
        id=uuid4(),
        conversation_id=thread.id,
        question=body.question,
        task=body.task,
        response=response,
        retrieval_profile=response["retrieval_profile"],
    )
    session.add(turn)
    session.flush()
    # Bind all retrieved sources so revocation also protects saved failed/abstaining turns.
    for item in ctx:
        session.add(
            models.CopilotTurnSource(
                turn_id=turn.id, document_id=UUID(item.document_id), chunk_id=UUID(item.chunk_id)
            )
        )
    audit(
        session,
        request,
        "copilot.question",
        turn.id,
        actor,
        metadata={"task": body.task, "mode": response["mode"], "status": response["status"]},
    )
    session.commit()
    return {"conversation_id": thread.id, "turn_id": turn.id, **response}


def history(
    session: Session, actor: Actor, cid: UUID, offset: int, limit: int
) -> list[dict[str, Any]]:
    conversation(session, actor, cid)
    # Load only IDs/times until the source ACL check passes; revoked text stays in storage.
    turns = session.execute(
        select(models.CopilotTurn.id, models.CopilotTurn.created_at)
        .where(models.CopilotTurn.conversation_id == cid)
        .order_by(models.CopilotTurn.created_at, models.CopilotTurn.id)
        .offset(offset)
        .limit(limit)
    ).all()
    output: list[dict[str, Any]] = []
    for turn in turns:
        ids = set(
            session.scalars(
                select(models.CopilotTurnSource.document_id).where(
                    models.CopilotTurnSource.turn_id == turn.id
                )
            )
        )
        current = set(
            session.scalars(
                permitted(actor)
                .with_only_columns(models.ComplianceDocument.id)
                .where(models.ComplianceDocument.id.in_(ids))
                .with_for_update(read=True)
            )
        )
        visible = ids <= current
        record: dict[str, Any] = {
            "id": turn.id,
            "created_at": turn.created_at,
            "redacted": not visible,
        }
        if visible:
            row = session.get(models.CopilotTurn, turn.id)
            if row is None:
                raise HTTPException(404, "Turn not found")
            record.update({"question": row.question, "response": row.response})
        output.append(record)
    return output
