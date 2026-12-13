from datetime import UTC, datetime

import pytest

from app.modules.risk.erm.analytics import heatmap, portfolio, trends
from app.modules.risk.erm.domain import Policy, score


def when(month, day=1):
    return datetime(2026, month, day, tzinfo=UTC)


def sources():
    events = [
        {
            "risk_id": "risk",
            "at": when(1),
            "version": 1,
            "state": {"status": "open", "assessment_stale": True},
        },
        {
            "risk_id": "risk",
            "at": when(1, 2),
            "version": 2,
            "state": {"status": "open", "assessment_stale": False},
        },
        {
            "risk_id": "risk",
            "at": when(2, 2),
            "version": 3,
            "state": {"status": "open", "assessment_stale": True},
        },
        {
            "risk_id": "risk",
            "at": when(3, 2),
            "version": 4,
            "state": {"status": "closed", "assessment_stale": False},
        },
    ]
    result = score(Policy(), 5, 5, 1, "0.8", "financial")
    assessments = [{"id": "a", "risk_id": "risk", "at": when(1, 2), "score": result}]
    return events, assessments


def test_heatmap_has_all_25_cells_no_residual_coordinate_invention():
    events, assessments = sources()
    result = heatmap(portfolio(events, assessments, when(1, 3)))
    assert len(result["cells"]) == 25
    assert sum(c["count"] for c in result["cells"]) == 1
    assert next(c for c in result["cells"] if c["likelihood"] == c["impact"] == 5)["count"] == 1
    assert result["unscored_or_stale"] == 0


def test_asof_stale_closed_future_and_empty_states():
    events, assessments = sources()
    assert heatmap(portfolio(events, assessments, when(1)))["unscored_or_stale"] == 1
    assert heatmap(portfolio(events, assessments, when(2, 3)))["unscored_or_stale"] == 1
    assert portfolio(events, assessments, when(3, 3)) == []
    assert heatmap([])["open_risks"] == 0
    with pytest.raises(ValueError):
        portfolio(events, assessments, datetime(2026, 1, 1))


def test_monthly_latest_per_risk_without_double_counting_and_null_not_zero():
    events, assessments = sources()
    result = trends(events, assessments, when(1), when(3, 3))
    assert [r["scored"] for r in result] == [1, 0, 0]
    assert [r["mean_residual"] for r in result] == ["5.0000", None, None]
    assert [r["open_risks"] for r in result] == [1, 1, 0]
    for start, end in (
        (when(3), when(1)),
        (datetime(2026, 1, 1), when(3)),
        (when(1), datetime(2030, 1, 1, tzinfo=UTC)),
    ):
        with pytest.raises(ValueError):
            trends(events, assessments, start, end)


def test_mixed_policy_means_are_unavailable_not_a_comparable_portfolio_score():
    events, assessments = sources()
    other = score(Policy(impact=("A", "B", "C", "D", "E")), 1, 1, 1, "0", "financial")
    events.append(
        {
            "risk_id": "other",
            "at": when(1, 2),
            "version": 1,
            "state": {"status": "open", "assessment_stale": False},
        }
    )
    assessments.append({"id": "other", "risk_id": "other", "at": when(1, 2), "score": other})
    result = trends(events, assessments, when(1), when(1, 3))[0]
    assert result["scored"] == 2 and result["mixed_policy_configurations"]
    assert result["mean_residual"] is None


def test_month_boundaries_use_utc_not_caller_offset():
    result = trends(
        [],
        [],
        datetime.fromisoformat("2026-02-01T00:30:00+02:00"),
        datetime.fromisoformat("2026-02-02T00:00:00+00:00"),
    )
    assert [row["month"] for row in result] == ["2026-01", "2026-02"]
