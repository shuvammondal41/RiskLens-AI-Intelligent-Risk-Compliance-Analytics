"""Disposable PostgreSQL and real HTTP lifecycle gate, including replay and deactivation."""

import os
import secrets
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app import models
from app.core.config import Settings
from app.main import create_app
from app.modules.identity.crypto import hash_password, issue_access
from app.modules.identity.models import AuthSession, Department, RefreshToken, Role, User, UserRole
from app.modules.identity.permissions import permissions_for
from tests.backend.integration.test_migrations import disposable_database, migrate  # noqa: F401

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MIGRATION_TESTS") != "1", reason="Disposable PostgreSQL required"
    ),
]
ORIGIN = {"Origin": "http://localhost:5173"}


@pytest.fixture
def auth_system(disposable_database):  # noqa: F811
    migrate(disposable_database, "head")
    factory = sessionmaker(disposable_database, expire_on_commit=False)
    password = secrets.token_urlsafe(24)
    encoded = hash_password(password)
    identities = {}
    with factory.begin() as session:
        roles = {str(r.code): r.id for r in session.scalars(select(Role))}
        department = Department(id=uuid4(), code=str(uuid4()), name="Synthetic identity department")
        session.add(department)
        session.flush()
        for code, role_id in roles.items():
            user = User(
                id=uuid4(),
                email=f"{code}@example.invalid",
                display_name="Synthetic " + code,
                password_hash=encoded,
                department_id=None if code == "admin" else department.id,
            )
            session.add(user)
            session.flush()
            session.add(UserRole(user_id=user.id, role_id=role_id))
            identities[code] = user.id
    settings = Settings(
        db_name=disposable_database.url.database,
        environment="test",
        rag_provider="offline",
        rag_allow_external=False,
        auth_signing_key=SecretStr(secrets.token_hex(32)),
    )
    with TestClient(create_app(settings)) as client:
        # Setup and migration checks use the owner. Requests use the actual application pool.
        with client.app.state.engine.connect() as conn:
            assert conn.scalar(text("SELECT current_user")) == "risklens_app"
            assert (
                conn.scalar(text("SELECT current_database()")) == disposable_database.url.database
            )
        yield client, factory, password, identities


def sign_in(client, password, role="analyst"):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": f"{role}@example.invalid", "password": password},
        headers=ORIGIN,
    )
    assert response.status_code == 200
    assert "HttpOnly" in response.headers.get_list("set-cookie")[0]
    assert response.headers["Cache-Control"] == "no-store"
    return response.json()["access_token"]


def csrf(client):
    return {
        **ORIGIN,
        "X-CSRF-Token": client.cookies.get("risklens_csrf"),
        "Content-Type": "application/json",
    }


def test_shell_permission_contract_and_scoped_reports(auth_system):
    client, factory, password, identities = auth_system
    with factory.begin() as session:
        department = session.get(User, identities["analyst"]).department_id
        other = uuid4()
        session.add(Department(id=other, code=other.hex, name="Outside scope"))
        dataset = models.DatasetGenerationRun(
            name="Synthetic reporting scope",
            version=1,
            seed=1,
            generator_version="test",
            schema_version="0012",
            config_hash="a" * 64,
            reporting_start=date(2025, 1, 1),
            reporting_end=date(2025, 1, 31),
        )
        session.add(dataset)
        session.flush()
        dataset_id = dataset.id
        vendor = models.Vendor(
            dataset_id=dataset_id,
            source_record_id="vendor",
            vendor_number="V1",
            name="Synthetic vendor",
            tax_identifier="exclude-private-fields",
        )
        session.add(vendor)
        session.flush()
        for number, scope in (("allowed", department), ("denied", other)):
            session.add(
                models.Invoice(
                    dataset_id=dataset_id,
                    vendor_id=vendor.id,
                    department_id=scope,
                    source_record_id=number,
                    invoice_number=number,
                    invoice_date=date(2025, 1, 1),
                    due_date=date(2025, 1, 31),
                    currency="USD",
                    net_amount=Decimal("100.1234"),
                    gross_amount=Decimal("100.1234"),
                )
            )
        session.flush()
        dataset.status = "ready"
        dataset.record_count = 2
        dataset.output_checksum = "b" * 64
        dataset.completed_at = datetime.now(UTC)

    for role in ("analyst", "auditor", "viewer", "admin"):
        access = sign_in(client, password, role)
        headers = {"Authorization": f"Bearer {access}"}
        account = client.get("/api/v1/auth/me", headers=headers)
        assert account.status_code == 200
        assert account.json()["permissions"] == permissions_for(role)
        assert account.json()["display_name"] == "Synthetic " + role
        assert "password_hash" not in account.json()
        scopes = client.get("/api/v1/reports/datasets", headers=headers)
        assert scopes.status_code == 200
        # No risk rows exist, so the invoice-only dataset is not disclosed to a viewer.
        if role == "viewer":
            assert scopes.json() == []
        else:
            assert scopes.json() == [
                {
                    "id": str(dataset_id),
                    "name": "Synthetic reporting scope",
                    "version": 1,
                    "reporting_start": "2025-01-01",
                    "reporting_end": "2025-01-31",
                }
            ]
        params = {"dataset_id": str(dataset_id)}
        records = client.get("/api/v1/transactions", headers=headers, params=params)
        assert records.status_code == (403 if role == "viewer" else 200)
        if role != "viewer":
            assert "exclude-private-fields" not in records.text
            assert all(r["gross_amount"] == "100.1234" for r in records.json())
            assert {r["invoice_number"] for r in records.json()} == (
                {"allowed", "denied"} if role == "admin" else {"allowed"}
            )
        for path in ("/anomalies/runs", "/audits/remediation"):
            result = client.get(
                "/api/v1" + path,
                headers=headers,
                params={**params, "as_of": "2025-01-31"},
            )
            assert result.status_code == (403 if role == "viewer" else 200)
        export_url = "/api/v1/reports/risk-trends/export"
        window = {"start": "2025-01-01T00:00:00Z", "end": "2025-01-31T00:00:00Z"}
        exported = client.get(export_url, headers=headers, params={**params, **window})
        assert exported.status_code == (403 if role == "viewer" else 200)
        if role != "viewer":
            assert exported.json()["months"][0]["open_risks"] == 0
            unknown = uuid4()
            denied = client.get(
                export_url, headers=headers, params={"dataset_id": str(unknown), **window}
            )
            assert denied.status_code == 404
            with factory() as session:
                events = session.scalars(
                    select(models.AuditLog).where(
                        models.AuditLog.action == "reports.risk_trends.export",
                        models.AuditLog.actor_id == identities[role],
                    )
                )
                assert {event.object_id: event.outcome for event in events} == {
                    dataset_id: "success",
                    unknown: "denied",
                }
        logs = client.get("/api/v1/audit-logs", headers=headers)
        assert logs.status_code == (200 if role == "admin" else 403)
        if role == "admin":
            assert logs.json() and "safe_metadata" not in logs.text


def test_rotation_replay_revokes_access_and_database_stores_hashes(auth_system):
    client, factory, password, identities = auth_system
    access = sign_in(client, password)
    old = client.cookies.get("risklens_refresh")
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"}).status_code
        == 200
    )
    assert (
        client.get("/api/v1/users", headers={"Authorization": f"Bearer {access}"}).status_code
        == 403
    )
    assert client.post("/api/v1/auth/refresh", json={}, headers=ORIGIN).status_code == 403
    rotated = client.post("/api/v1/auth/refresh", json={}, headers=csrf(client))
    assert rotated.status_code == 200 and client.cookies.get("risklens_refresh") != old
    with factory() as session:
        hashes = list(session.scalars(select(RefreshToken.token_hash)))
        assert len(hashes) == 2 and all(len(h) == 64 and h != old for h in hashes)
    client.cookies.set("risklens_refresh", old, domain="testserver.local", path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh", json={}, headers=csrf(client)).status_code == 401
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {rotated.json()['access_token']}"}
        ).status_code
        == 401
    )
    with factory() as session:
        assert session.scalar(select(AuthSession.revoked_at)) is not None


def test_logout_deactivation_and_current_role_check(auth_system):
    client, factory, password, identities = auth_system
    access = sign_in(client, password, "viewer")
    assert (
        client.post(
            "/api/v1/control-runs", json={}, headers={"Authorization": f"Bearer {access}"}
        ).status_code
        == 403
    )
    with factory.begin() as session:
        session.get(User, identities["viewer"]).is_active = False
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"}).status_code
        == 401
    )
    access = sign_in(client, password, "analyst")
    assert client.post("/api/v1/auth/logout", json={}, headers=csrf(client)).status_code == 204
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"}).status_code
        == 401
    )


def test_login_rate_limit_and_generic_failure(auth_system):
    client, _, _, _ = auth_system
    for _ in range(5):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "unknown@example.invalid", "password": "synthetic wrong password"},
            headers=ORIGIN,
        )
        assert response.status_code == 401 and "unknown@" not in response.text
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "unknown@example.invalid", "password": "synthetic wrong password"},
            headers=ORIGIN,
        ).status_code
        == 429
    )


def test_migration_refuses_loss_of_session_history(auth_system):
    client, factory, password, _ = auth_system
    sign_in(client, password)
    with factory() as session:
        engine = session.get_bind()
    with pytest.raises(DBAPIError):
        migrate(engine, "0009", downgrade=True)


def test_user_session_binding_and_expired_session(auth_system):
    client, factory, password, identities = auth_system
    access = sign_in(client, password)
    with factory() as session:
        family = session.scalar(select(AuthSession))
        sid = family.id
    forged_binding = issue_access(
        client.app.state.settings.auth_signing_key.get_secret_value(), identities["admin"], sid, 5
    )
    assert (
        client.get(
            "/api/v1/users", headers={"Authorization": f"Bearer {forged_binding}"}
        ).status_code
        == 401
    )
    with factory.begin() as session:
        family = session.get(AuthSession, sid)
        # Preserve DB expiry integrity while simulating a session that has elapsed.
        family.created_at = datetime.now(UTC) - timedelta(hours=2)
        family.expires_at = datetime.now(UTC) - timedelta(hours=1)
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"}).status_code
        == 401
    )


def test_administrator_update_revokes_sessions_and_keeps_final_administrator(auth_system):
    client, factory, password, identities = auth_system
    old = sign_in(client, password)
    admin = sign_in(client, password, "admin")
    auth = {"Authorization": f"Bearer {admin}"}
    with factory() as session:
        department = session.get(User, identities["analyst"]).department_id
    update = {"role": "analyst", "department_id": str(department), "is_active": False}
    assert (
        client.put(f"/api/v1/users/{identities['analyst']}", json=update, headers=auth).status_code
        == 200
    )
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old}"}).status_code == 401
    )
    assert (
        client.put(
            f"/api/v1/users/{identities['admin']}",
            json={"role": "admin", "is_active": False},
            headers=auth,
        ).status_code
        == 409
    )
    assert client.get("/api/v1/users", headers=auth).status_code == 200
