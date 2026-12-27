import logging
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.api.health import get_database_checker
from app.core.config import Settings, get_settings
from app.main import app as fastapi_app


def test_health_live(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_ready_ok(client: TestClient) -> None:
    received_urls: list[str] = []

    def check(database_url: str) -> None:
        received_urls.append(database_url)

    settings = Settings(
        database_url="postgresql+psycopg://user:secret@db:5432/test",
    )
    fastapi_app.dependency_overrides[get_settings] = lambda: settings
    fastapi_app.dependency_overrides[get_database_checker] = lambda: check

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
    assert received_urls == [settings.database_url]


def test_health_ready_database_error_returns_safe_503(
    client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.ERROR)

    def failing_check(database_url: str) -> None:
        raise RuntimeError(f"could not connect to {database_url}")

    settings = Settings(
        database_url="postgresql+psycopg://user:secret@db:5432/test",
    )
    fastapi_app.dependency_overrides[get_settings] = lambda: settings
    fastapi_app.dependency_overrides[get_database_checker] = lambda: failing_check

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}
    assert "Database readiness check failed: RuntimeError" in caplog.text
    assert "RuntimeError" not in response.text
    for text in (response.text, caplog.text):
        assert "secret" not in text
        assert "postgresql" not in text
        assert "could not connect" not in text


def test_health_ready_without_database_url_returns_safe_503(client: TestClient) -> None:
    settings = Settings(database_url="")
    fastapi_app.dependency_overrides[get_settings] = lambda: settings

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}
    assert "configured" not in response.text


def test_openapi_metadata(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "MIT Extended Dataset API"
    assert schema["info"]["version"] == "0.1.0"


def test_openapi_lists_health_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/health/live" in paths
    assert "/health/ready" in paths


@pytest.mark.parametrize(
    ("origin", "allowed"),
    [
        ("http://localhost:3000", True),
        ("https://research.example.org", True),
        ("https://not-allowed.example.org", False),
    ],
)
def test_cors_origins_are_enforced(origin: str, allowed: bool) -> None:
    from app.main import create_app

    settings = Settings(
        cors_origins="http://localhost:3000, https://research.example.org",
    )
    test_app = create_app(settings)

    with TestClient(test_app) as test_client:
        response = test_client.options(
            "/health/live",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
            },
        )

    if allowed:
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
    else:
        assert "access-control-allow-origin" not in response.headers


def test_database_checker_signature() -> None:
    from app.database.health import check_database_connection

    checker: Callable[[str], None] = check_database_connection
    with pytest.raises(RuntimeError):
        checker("")
