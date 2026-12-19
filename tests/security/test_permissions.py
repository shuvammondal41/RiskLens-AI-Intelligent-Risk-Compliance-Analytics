import ast
from pathlib import Path
from uuid import uuid4

import pytest

from app.modules.identity.permissions import (
    ROLE_NAMES,
    ROUTE_ROLES,
    authorize_route,
    mask_email,
    permissions_for,
    same_department,
)

ROOT = Path(__file__).parents[2]
PUBLIC = {
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/refresh"),
    ("POST", "/api/v1/auth/logout"),
}


def test_every_business_route_is_explicitly_protected_and_registered():
    found = set()
    for path in (ROOT / "backend/app/modules").rglob("api.py"):
        tree = ast.parse(path.read_text())
        router = next(
            node.value
            for node in tree.body
            if isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Call)
            and getattr(node.value.func, "id", "") == "APIRouter"
        )
        prefix = next(ast.literal_eval(k.value) for k in router.keywords if k.arg == "prefix")
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                if (
                    not isinstance(dec, ast.Call)
                    or not isinstance(dec.func, ast.Attribute)
                    or getattr(dec.func.value, "id", "") != "router"
                ):
                    continue
                route = (dec.func.attr.upper(), prefix + ast.literal_eval(dec.args[0]))
                assert route not in found
                found.add(route)
                if route not in PUBLIC:
                    assert route in ROUTE_ROLES, route
                    assert any(
                        isinstance(d, ast.Name) and d.id in {"ACTOR", "PRINCIPAL"}
                        for d in node.args.defaults
                    ), route
    assert found == set(ROUTE_ROLES) | PUBLIC


@pytest.mark.parametrize("method,path", list(ROUTE_ROLES))
def test_viewer_is_read_only_aggregate_reports_or_own_identity(method, path):
    permitted = method == "GET" and path in {
        "/api/v1/auth/me",
        "/api/v1/reports/datasets",
        "/api/v1/reports/executive",
        "/api/v1/risks/heatmap",
        "/api/v1/risks/trends",
    }
    if permitted:
        authorize_route("viewer", method, path)
    else:
        with pytest.raises(PermissionError):
            authorize_route("viewer", method, path)


@pytest.mark.parametrize("role", [*ROLE_NAMES, "unknown"])
def test_navigation_permissions_follow_the_live_route_allowlist(role):
    grants = permissions_for(role)
    for (method, path), roles in ROUTE_ROLES.items():
        assert (f"{method} {path}" in grants) == (role in roles)
    assert ("GET /api/v1/audit-logs" in grants) == (role == "admin")
    assert ("GET /api/v1/reports/risk-trends/export" in grants) == (
        role in {"admin", "analyst", "auditor"}
    )


@pytest.mark.parametrize("role", ["analyst", "auditor", "viewer", "superadmin", "", "ADMIN"])
def test_vertical_user_admin_escalation_rejected(role):
    with pytest.raises(PermissionError):
        authorize_route(role, "POST", "/api/v1/users")


@pytest.mark.parametrize("role", list(ROLE_NAMES))
def test_unknown_routes_deny_by_default(role):
    with pytest.raises(PermissionError):
        authorize_route(role, "POST", "/api/v1/new-unreviewed-endpoint")


def test_remediation_assignment_and_verification_are_separate_grants():
    route = "/api/v1/audits/findings/{finding_id}/tasks"
    verification = route + "/{task_id}/verification"
    authorize_route("analyst", "POST", route)
    authorize_route("auditor", "POST", verification)
    for role in ("admin", "auditor", "viewer"):
        with pytest.raises(PermissionError):
            authorize_route(role, "POST", route)
    with pytest.raises(PermissionError):
        authorize_route("analyst", "POST", verification)


def test_role_boundaries():
    authorize_route("admin", "POST", "/api/v1/users")
    authorize_route("analyst", "POST", "/api/v1/control-runs")
    with pytest.raises(PermissionError):
        authorize_route("analyst", "POST", "/api/v1/control-exceptions/{exception_id}/reviews")
    with pytest.raises(PermissionError):
        authorize_route("admin", "POST", "/api/v1/audits/findings/{finding_id}/actions")
    authorize_route("analyst", "POST", "/api/v1/audits/findings/{finding_id}/actions")
    authorize_route("auditor", "POST", "/api/v1/audits/findings/{finding_id}/actions")


def test_horizontal_scope_and_masking():
    a, b = uuid4(), uuid4()
    same_department(a, a)
    same_department(None, b)
    with pytest.raises(PermissionError):
        same_department(a, b)
    assert mask_email("sensitive@example.invalid") == "***@example.invalid"


@pytest.mark.parametrize(
    "new_role,new_active,another",
    [
        ("analyst", True, False),
        ("admin", False, False),
        ("auditor", False, False),
    ],
)
def test_last_active_administrator_cannot_be_lost(new_role, new_active, another):
    from app.modules.identity.permissions import retain_administrator

    with pytest.raises(ValueError):
        retain_administrator("admin", True, new_role, new_active, another)


@pytest.mark.parametrize(
    "current,active,role,new_active,another",
    [
        ("admin", True, "admin", True, False),
        ("admin", True, "analyst", True, True),
        ("admin", False, "viewer", False, False),
        ("analyst", True, "viewer", False, False),
    ],
)
def test_legitimate_account_changes_preserve_guard(current, active, role, new_active, another):
    from app.modules.identity.permissions import retain_administrator

    retain_administrator(current, active, role, new_active, another)
