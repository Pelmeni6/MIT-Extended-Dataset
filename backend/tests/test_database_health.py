from typing import cast
from unittest.mock import MagicMock

import pytest
from sqlalchemy import TextClause

from app.database import health


def test_check_database_connection_executes_select_and_disposes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = MagicMock()
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value = connection
    create_engine = MagicMock(return_value=engine)
    monkeypatch.setattr(health, "create_engine", create_engine)

    health.check_database_connection("postgresql+psycopg://user:pass@localhost:5432/db")

    create_engine.assert_called_once_with(
        "postgresql+psycopg://user:pass@localhost:5432/db",
        connect_args={"connect_timeout": 2},
    )
    connection.execute.assert_called_once()
    statement = cast(TextClause, connection.execute.call_args.args[0])
    assert statement.text == "SELECT 1"
    engine.dispose.assert_called_once_with()


def test_check_database_connection_passes_custom_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = MagicMock()
    create_engine = MagicMock(return_value=engine)
    monkeypatch.setattr(health, "create_engine", create_engine)

    health.check_database_connection(
        "postgresql+psycopg://user:pass@localhost:5432/db",
        connect_timeout=5,
    )

    create_engine.assert_called_once_with(
        "postgresql+psycopg://user:pass@localhost:5432/db",
        connect_args={"connect_timeout": 5},
    )
    engine.dispose.assert_called_once_with()


def test_check_database_connection_propagates_error_and_disposes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = MagicMock()
    connection.execute.side_effect = RuntimeError("query failed")
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value = connection
    monkeypatch.setattr(health, "create_engine", MagicMock(return_value=engine))

    with pytest.raises(RuntimeError, match="query failed"):
        health.check_database_connection("postgresql+psycopg://user:secret@localhost/db")

    engine.dispose.assert_called_once_with()
