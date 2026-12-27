from pathlib import Path

import pytest

from app.core.config import (
    BACKEND_DIR,
    PROJECT_ROOT,
    ROOT_ENV_FILE,
    Settings,
)

ENV_NAMES = ("APP_ENV", "DATABASE_URL", "CORS_ORIGINS", "BACKEND_PORT")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", None)


def test_root_env_file_points_to_project_root() -> None:
    assert BACKEND_DIR.name == "backend"
    assert BACKEND_DIR.parent == PROJECT_ROOT
    assert ROOT_ENV_FILE == PROJECT_ROOT / ".env"


def test_settings_defaults() -> None:
    settings = Settings()

    assert settings.app_env == "development"
    assert settings.database_url == ""
    assert settings.backend_port == 8000
    assert settings.cors_origins_list == ["http://localhost:3000"]


def test_settings_read_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://user:pass@localhost:5432/db",
    )
    monkeypatch.setenv("BACKEND_PORT", "8010")
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "http://localhost:3000, https://example.org , ,",
    )

    settings = Settings()

    assert settings.app_env == "test"
    assert settings.database_url == "postgresql+psycopg://user:pass@localhost:5432/db"
    assert settings.backend_port == 8010
    assert settings.cors_origins_list == [
        "http://localhost:3000",
        "https://example.org",
    ]


def test_settings_read_optional_env_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "APP_ENV=development",
                "DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/db",
                "BACKEND_PORT=8001",
                "CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000",
                "POSTGRES_USER=mit_extended",
                "NEXT_PUBLIC_API_BASE_URL=http://localhost:8000",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setitem(Settings.model_config, "env_file", env_file)

    settings = Settings()

    assert settings.app_env == "development"
    assert settings.backend_port == 8001
    assert settings.cors_origins_list == [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]


def test_missing_env_file_is_not_required(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(Settings.model_config, "env_file", tmp_path / "missing.env")

    settings = Settings()

    assert settings.app_env == "development"
    assert settings.cors_origins_list == ["http://localhost:3000"]


def test_invalid_backend_port_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BACKEND_PORT", "70000")

    with pytest.raises(ValueError):
        Settings()


@pytest.mark.parametrize(
    "cors_origins",
    ["*", "http://localhost:3000,*", "https://*.example.org"],
)
def test_wildcard_cors_origin_is_rejected(cors_origins: str) -> None:
    with pytest.raises(ValueError, match="wildcard"):
        Settings(cors_origins=cors_origins)
