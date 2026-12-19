from datetime import date
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.modules.identity.permissions import authorize_route
from app.modules.reporting.executive import currency_totals, executive, ratio
from app.modules.risk.controls.access import Actor


def test_money_is_aggregated_once_per_currency_without_float_conversion():
    assert currency_totals(
        [
            ("USD", Decimal("0.1000")),
            ("EUR", Decimal("7.2500")),
            ("USD", Decimal("0.2000")),
        ]
    ) == {"EUR": "7.2500", "USD": "0.3000"}


def test_rates_need_a_real_denominator():
    assert ratio(0, 0) is None
    assert ratio(1, 3) == "33.33"
    assert ratio(0, 5) == "0.00"


def test_executive_summary_requires_a_live_role_grant():
    for role in ("admin", "analyst", "auditor", "viewer"):
        authorize_route(role, "GET", "/api/v1/reports/executive")


def test_invalid_range_is_rejected_before_database_access():
    session = Mock()
    actor = Actor(uuid4(), "admin", None)
    with pytest.raises(HTTPException) as error:
        executive(session, actor, uuid4(), date(2026, 2, 2), date(2026, 2, 1), None)
    assert error.value.status_code == 422
    assert session.mock_calls == []


def test_department_scope_is_rejected_before_database_access():
    session = Mock()
    actor = Actor(uuid4(), "analyst", uuid4())
    with pytest.raises(HTTPException) as error:
        executive(session, actor, uuid4(), date(2026, 1, 1), date(2026, 1, 2), uuid4())
    assert error.value.status_code == 403
    assert session.mock_calls == []


def test_indicator_denominators_exclude_unevaluated_and_preserve_unknown():
    from app.modules.reporting.executive import indicators

    rows = indicators(
        {
            "RC-001": {"records_processed": 5, "exception_count": 1, "not_evaluated": [{}, {}]},
            "RC-003": {"records_processed": 10, "exception_count": 0},
            "RC-006": {"records_processed": 2, "exception_count": 0, "not_evaluated": [{}, {}]},
        }
    )
    assert {r["rule"]: r["percent"] for r in rows} == {
        "RC-001": "33.33",
        "RC-003": "0.00",
        "RC-006": None,
    }
    assert all(row["percent"] is None for row in indicators({}))


def test_bad_run_cannot_hide_in_aggregate_coverage():
    from app.modules.reporting.executive import indicators

    with pytest.raises(HTTPException) as error:
        indicators(
            {
                "RC-001": {"records_processed": 10, "exception_count": 0},
                "RC-003": {"records_processed": 1, "exception_count": 2},
            }
        )
    assert error.value.status_code == 409
