from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.security import create_session_token, hash_password
from app.main import app as fastapi_app

SECRET = "s" * 48
PASSWORD = "synthetic-test-admin-password"


def auth_settings() -> Settings:
    settings = Settings(
        admin_username="operator",
        admin_password_hash=hash_password(PASSWORD),
        admin_session_secret=SECRET,
        admin_session_ttl_seconds=300,
    )
    return settings


def test_admin_login_returns_bearer_token_and_me_requires_it(client: TestClient) -> None:
    fastapi_app.dependency_overrides[get_settings] = lambda: auth_settings()

    response = client.post(
        "/api/v1/admin/auth/login",
        json={"username": "operator", "password": PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert "expires_at" in body

    anonymous = client.get("/api/v1/admin/auth/me")
    assert anonymous.status_code == 401
    assert anonymous.headers["www-authenticate"] == "Bearer"

    authorized = client.get(
        "/api/v1/admin/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert authorized.status_code == 200
    assert authorized.json() == {"subject": "operator", "role": "admin"}


def test_admin_login_rejects_wrong_credentials(client: TestClient) -> None:
    fastapi_app.dependency_overrides[get_settings] = lambda: auth_settings()

    wrong_password = client.post(
        "/api/v1/admin/auth/login",
        json={"username": "operator", "password": "wrong-password"},
    )
    wrong_username = client.post(
        "/api/v1/admin/auth/login",
        json={"username": "other", "password": PASSWORD},
    )

    assert wrong_password.status_code == 401
    assert wrong_password.json() == {"detail": "Invalid username or password"}
    assert wrong_username.status_code == 401
    assert wrong_username.json() == {"detail": "Invalid username or password"}


def test_admin_login_unavailable_when_not_configured(client: TestClient) -> None:
    fastapi_app.dependency_overrides[get_settings] = lambda: Settings()

    login = client.post(
        "/api/v1/admin/auth/login",
        json={"username": "operator", "password": PASSWORD},
    )
    anonymous = client.get("/api/v1/admin/auth/me")
    with_token = client.get(
        "/api/v1/admin/auth/me",
        headers={"Authorization": "Bearer synthetic.invalid-token"},
    )

    assert login.status_code == 503
    assert login.json() == {"detail": "Admin authentication is not configured"}
    assert anonymous.status_code == 401
    assert with_token.status_code == 503


def test_admin_rejects_invalid_and_expired_tokens(client: TestClient) -> None:
    fastapi_app.dependency_overrides[get_settings] = lambda: auth_settings()
    expired_token, _ = create_session_token(
        "operator",
        "admin",
        SECRET,
        ttl_seconds=60,
        now=datetime.now(UTC) - timedelta(hours=1),
    )
    wrong_secret_token, _ = create_session_token("operator", "admin", "x" * 48, ttl_seconds=60)

    for token in (expired_token, wrong_secret_token, "malformed-token"):
        response = client.get(
            "/api/v1/admin/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401
        assert response.json() == {"detail": "Invalid or expired token"}


def test_admin_rejects_non_admin_role(client: TestClient) -> None:
    fastapi_app.dependency_overrides[get_settings] = lambda: auth_settings()
    token, _ = create_session_token("viewer", "reviewer", SECRET, ttl_seconds=60)

    response = client.get(
        "/api/v1/admin/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "Insufficient permissions"}


def test_no_public_admin_registration_endpoint(client: TestClient) -> None:
    fastapi_app.dependency_overrides[get_settings] = lambda: auth_settings()

    response = client.post(
        "/api/v1/admin/auth/register",
        json={"username": "new-user", "password": "synthetic-test-password"},
    )

    assert response.status_code == 404


def test_openapi_documents_admin_endpoints_as_protected(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    paths = schema["paths"]
    assert "/api/v1/admin/auth/login" in paths
    assert "/api/v1/admin/sources" in paths
    assert "HTTPBearer" in schema["components"]["securitySchemes"]
    assert "security" not in paths["/api/v1/admin/auth/login"].get("post", {})
    assert paths["/api/v1/admin/sources"]["get"]["security"] == [{"HTTPBearer": []}]


@pytest.mark.parametrize("payload", [{}, {"username": "", "password": PASSWORD}])
def test_admin_login_validates_payload(
    client: TestClient,
    payload: dict[str, object],
) -> None:
    fastapi_app.dependency_overrides[get_settings] = lambda: auth_settings()

    response = client.post("/api/v1/admin/auth/login", json=payload)

    assert response.status_code == 422
