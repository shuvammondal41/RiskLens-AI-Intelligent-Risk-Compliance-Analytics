import pytest

from app.modules.identity.permissions import ROUTE_ROLES, authorize_route

GOVERNANCE_ROUTES = [key for key in ROUTE_ROLES if key[1].startswith("/api/v1/model-governance/")]


@pytest.mark.parametrize("method,path", GOVERNANCE_ROUTES)
def test_governance_routes_do_not_expose_models_to_viewers(method, path):
    with pytest.raises(PermissionError):
        authorize_route("viewer", method, path)
    with pytest.raises(PermissionError):
        authorize_route("unknown", method, path)


def test_monitoring_and_policy_edits_are_not_auditor_write_permissions():
    assert len(GOVERNANCE_ROUTES) == 13
    for method, path in [
        ("POST", "/api/v1/model-governance/versions/{version_id}/drift"),
        ("PUT", "/api/v1/model-governance/versions/{version_id}/card"),
    ]:
        with pytest.raises(PermissionError):
            authorize_route("auditor", method, path)
        authorize_route("admin", method, path)
    with pytest.raises(PermissionError):
        authorize_route("admin", "DELETE", "/api/v1/model-governance/versions/{version_id}/card")
