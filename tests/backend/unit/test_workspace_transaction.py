from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.modules.reporting.api import transaction_detail, transactions


def test_transaction_search_uses_bounded_query_with_bound_parameters() -> None:
    session = MagicMock()
    session.execute.return_value = []
    actor = MagicMock(department_id=uuid4())
    transactions(
        dataset_id=uuid4(),
        search="vendor%' OR true --",
        status="posted",
        actor=actor,
        session=session,
        limit=26,
        offset=25,
    )
    statement = session.execute.call_args.args[0]
    compiled = statement.compile()
    sql = str(compiled)
    assert "OR true --" not in sql
    # Both search columns bind the literal term and explicitly escape the wildcard.
    assert list(compiled.params.values()).count("vendor/%' OR true --") == 2
    assert sql.count("ESCAPE '/'") == 2
    assert "invoice_date DESC" in sql
    assert " LIMIT " in sql and " OFFSET " in sql


def test_transaction_detail_hides_out_of_scope_invoice() -> None:
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = None
    actor = MagicMock(department_id=uuid4())
    with pytest.raises(HTTPException) as error:
        transaction_detail(uuid4(), uuid4(), actor, session)
    assert error.value.status_code == 404
    assert session.get.call_count == 0
