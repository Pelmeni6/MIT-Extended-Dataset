from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import Settings
from app.core.security import (
    AdminIdentity,
    TokenError,
    create_session_token,
    decode_session_token,
    hash_password,
    verify_password,
)

ENV_NAMES = (
    "ADMIN_USERNAME",
    "ADMIN_PASSWORD_HASH",
    "ADMIN_SESSION_SECRET",
    "ADMIN_SESSION_TTL_SECONDS",
    "RAW_STORAGE_DIR",
)
SECRET = "s" * 48


@pytest.fixture(autouse=True)
def clean_admin_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", None)


def test_password_hash_roundtrip_and_salted() -> None:
    first = hash_password("synthetic-test-password")
    second = hash_password("synthetic-test-password")

    assert first.startswith("scrypt$")
    assert first != second
    assert verify_password("synthetic-test-password", first)
    assert verify_password("synthetic-test-password", second)
    assert not verify_password("wrong-password", first)


@pytest.mark.parametrize(
    "encoded_hash",
    [
        "",
        "plain-text",
        "scrypt$only-one-part",
        "scrypt$nothex$nothex",
        "other$aa$bb",
    ],
)
def test_verify_password_rejects_malformed_hashes(encoded_hash: str) -> None:
    assert not verify_password("synthetic-test-password", encoded_hash)


def test_hash_password_rejects_empty_password() -> None:
    with pytest.raises(ValueError):
        hash_password("")


def test_admin_settings_validation() -> None:
    assert not Settings().admin_auth_configured
    assert Settings(
        admin_username="operator",
        admin_password_hash=hash_password("synthetic-test-password"),
        admin_session_secret=SECRET,
    ).admin_auth_configured
    with pytest.raises(ValueError, match="ADMIN_SESSION_SECRET"):
        Settings(admin_session_secret="too-short")
    with pytest.raises(ValueError, match="ADMIN_PASSWORD_HASH"):
        Settings(admin_password_hash="not-a-scrypt-hash")


def test_default_raw_storage_path_is_within_backend() -> None:
    settings = Settings()

    assert settings.raw_storage_path.name == "raw_documents"
    assert settings.raw_storage_path.parent.name == "var"


def test_session_token_roundtrip_and_expiry() -> None:
    now = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
    token, expires_at = create_session_token(
        "operator",
        "admin",
        SECRET,
        ttl_seconds=60,
        now=now,
    )

    identity = decode_session_token(token, SECRET, now=now)

    assert identity == AdminIdentity(subject="operator", role="admin")
    assert expires_at == now + timedelta(seconds=60)
    identity_at_expiry_boundary = decode_session_token(
        token,
        SECRET,
        now=now + timedelta(seconds=59),
    )
    assert identity_at_expiry_boundary.subject == "operator"
    with pytest.raises(TokenError):
        decode_session_token(token, SECRET, now=now + timedelta(seconds=60))


def test_session_token_rejects_tampering_and_wrong_secret() -> None:
    token, _ = create_session_token("operator", "admin", SECRET, ttl_seconds=60)
    payload, signature = token.split(".")

    with pytest.raises(TokenError):
        decode_session_token(token, "x" * 48)
    with pytest.raises(TokenError):
        decode_session_token(f"{payload}.{signature[:-2]}aa", SECRET)
    with pytest.raises(TokenError):
        decode_session_token("not-a-token", SECRET)
    with pytest.raises(TokenError):
        decode_session_token(token, "")


def test_session_token_requires_non_empty_subject_and_secret() -> None:
    with pytest.raises(ValueError):
        create_session_token("", "admin", SECRET, ttl_seconds=60)
    with pytest.raises(ValueError):
        create_session_token("operator", "admin", "", ttl_seconds=60)
