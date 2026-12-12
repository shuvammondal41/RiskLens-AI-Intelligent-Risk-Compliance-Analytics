from copy import deepcopy
from datetime import UTC, date, datetime

from app.modules.risk.controls.engine import Scope, Snapshot

T = datetime(2025, 1, 6, 15, tzinfo=UTC)


def snapshot(tables, **kwargs):
    return Snapshot(
        deepcopy(tables),
        Scope(
            date(2025, 1, 1), date(2025, 1, 31), datetime(2025, 1, 31, 23, 59, tzinfo=UTC), **kwargs
        ),
    )
