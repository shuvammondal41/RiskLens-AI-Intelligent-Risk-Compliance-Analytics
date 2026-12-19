"""Real PostgreSQL/HTTP gate; never substitute SQLite for pgvector/ACL behavior."""

import os
from uuid import UUID

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app import models
from tests.backend.integration.test_authentication import auth_system, sign_in  # noqa: F401
from tests.backend.integration.test_migrations import disposable_database, migrate  # noqa: F401

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MIGRATION_TESTS") != "1", reason="Disposable PostgreSQL required"
    ),
]


def test_upload_index_query_owner_scope_revocation_and_rollback(auth_system):  # noqa: F811
    client, factory, password, identities = auth_system
    admin = {"Authorization": "Bearer " + sign_in(client, password, "admin")}
    raw = b"# Payment release\nFinance approval is required before payment execution."
    response = client.post(
        "/api/v1/copilot/documents",
        params={
            "filename": "policy.txt",
            "document_key": "copilot-fixture",
            "title": "Synthetic payment policy",
            "version": 1,
            "roles": ["admin", "analyst", "auditor"],
            "sensitivity": "synthetic",
        },
        content=raw,
        headers={**admin, "Content-Type": "text/plain"},
    )
    assert response.status_code == 201, response.text
    did = response.json()["id"]
    for _ in range(2):
        response = client.post(f"/api/v1/copilot/documents/{did}/index", json={}, headers=admin)
        assert response.status_code == 200 and response.json()["chunks"] == 1
    with factory() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(models.DocumentChunk)
                .where(models.DocumentChunk.document_id == UUID(did))
            )
            == 1
        )
        assert (
            session.scalar(
                text("SELECT vector_dims(embedding) FROM document_chunks WHERE document_id = :id"),
                {"id": did},
            )
            == 256
        )
    analyst = {"Authorization": "Bearer " + sign_in(client, password)}
    response = client.post(
        "/api/v1/copilot/questions",
        json={"question": "Who approves payment execution?", "document_ids": [did]},
        headers=analyst,
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["mode"] == "offline_retrieval" and not result["external_called"]
    assert result["citations"][0]["document_id"] == did
    cid = result["conversation_id"]
    # No exact content words shared with the source body.
    semantic = client.post(
        "/api/v1/copilot/questions",
        json={"question": "Disbursement consent", "document_ids": [did]},
        headers=analyst,
    ).json()
    assert semantic["retrieval_profile"] == "local-idf-concepts-v1"
    assert semantic["citations"][0]["document_id"] == did
    assert not semantic["external_called"]
    auditor = {"Authorization": "Bearer " + sign_in(client, password, "auditor")}
    assert client.get(f"/api/v1/copilot/conversations/{cid}", headers=auditor).status_code == 404
    assert (
        client.put(
            f"/api/v1/copilot/documents/{did}/access",
            json={"roles": ["admin", "auditor"]},
            headers=admin,
        ).status_code
        == 200
    )
    assert client.get(f"/api/v1/copilot/documents/{did}/source", headers=analyst).status_code == 404
    history = client.get(f"/api/v1/copilot/conversations/{cid}", headers=analyst).json()
    assert history[0]["redacted"] and "response" not in history[0] and "question" not in history[0]
    with factory() as session:
        engine = session.get_bind()
    with pytest.raises(DBAPIError):
        migrate(engine, "0010", downgrade=True)
