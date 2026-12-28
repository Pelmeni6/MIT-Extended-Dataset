from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    return Config(str(BACKEND_DIR / "alembic.ini"))


def test_alembic_has_single_head() -> None:
    script = ScriptDirectory.from_config(alembic_config())

    assert script.get_heads() == ["0002_initial_schema"]


def test_alembic_offline_upgrade_generates_sql(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://user:pass@localhost:5432/test",
    )

    command.upgrade(alembic_config(), "head", sql=True)

    captured = capsys.readouterr()
    assert "CREATE TABLE alembic_version" in captured.out
    assert "CREATE TYPE verification_status AS ENUM" in captured.out
    assert "CREATE TABLE sources" in captured.out
    assert "CREATE TABLE claims" in captured.out
    assert "CREATE TABLE evidence" in captured.out
    assert "CREATE TABLE people" in captured.out
    assert "CREATE TABLE admission_statistics" in captured.out
    assert "CREATE TABLE data_provenance" in captured.out
    assert "CREATE TABLE audit_logs" in captured.out
    assert "pass" not in captured.err
