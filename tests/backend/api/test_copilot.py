from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.core.database import get_session
from app.modules.intelligence.copilot import service
from app.modules.risk.controls.access import Actor


@pytest.mark.parametrize("path", ["/documents", "/conversations", "/sources/" + str(uuid4())])
def test_copilot_rejects_spoofed_identity(client, path):
    client.app.dependency_overrides[get_session] = lambda: MagicMock()
    response = client.get(
        "/api/v1/copilot" + path, headers={"X-Role": "admin", "X-User-ID": str(uuid4())}
    )
    assert response.status_code == 401


def test_document_acl_is_in_bound_sql_before_retrieval():
    actor = Actor(uuid4(), "analyst", uuid4())
    statement = service.permitted(actor).compile(dialect=postgresql.dialect())
    assert "EXISTS" in str(statement) and "document_role_access" in str(statement)
    assert "department_id" in str(statement) and "ingestion_version" in str(statement)
    assert (
        actor.department_id in statement.params.values() and "analyst" in statement.params.values()
    )
    assert str(actor.department_id) not in str(statement)


def test_conversation_idor_does_not_have_an_admin_bypass():
    session = MagicMock()
    session.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        service.conversation(session, Actor(uuid4(), "admin", None), uuid4())
    assert error.value.status_code == 404


def test_no_key_or_external_opt_in_means_no_provider(settings):
    assert service.provider(settings) is None


def test_revoked_history_is_redacted_before_response_text_is_loaded():
    from datetime import UTC, datetime
    from types import SimpleNamespace

    actor = Actor(uuid4(), "analyst", uuid4())
    session = MagicMock()
    session.scalar.return_value = SimpleNamespace(id=uuid4())
    session.execute.return_value.all.return_value = [
        SimpleNamespace(id=uuid4(), created_at=datetime.now(UTC))
    ]
    session.scalars.side_effect = [[uuid4()], []]
    result = service.history(session, actor, uuid4(), 0, 50)
    assert result[0]["redacted"] and "response" not in result[0]
    session.get.assert_not_called()


def test_document_source_reports_current_role_grants_without_bytes():
    from types import SimpleNamespace

    from app.modules.intelligence.copilot.api import source

    doc = SimpleNamespace(
        id=uuid4(),
        title="Synthetic policy",
        version=1,
        content_checksum="abc",
        media_type="text/plain",
        ingestion_metadata={"pages": []},
    )
    session = MagicMock()
    session.scalars.return_value.all.return_value = ["admin", "auditor"]
    with patch("app.modules.intelligence.copilot.api.service.document", return_value=doc):
        result = source(doc.id, Actor(uuid4(), "admin", None), session)
    assert result["roles"] == ["admin", "auditor"]
    assert "content" not in result
