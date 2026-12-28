import hmac
from dataclasses import dataclass
from datetime import datetime

from app.core.config import Settings
from app.core.security import (
    ADMIN_ROLE,
    AdminIdentity,
    create_session_token,
    verify_password,
)


class AuthenticationError(Exception):
    pass


class AuthNotConfiguredError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class AdminSession:
    access_token: str
    expires_at: datetime
    identity: AdminIdentity


def login_admin(settings: Settings, username: str, password: str) -> AdminSession:
    if not settings.admin_auth_configured:
        raise AuthNotConfiguredError("Admin authentication is not configured")
    username_matches = hmac.compare_digest(
        username.encode("utf-8"),
        settings.admin_username.encode("utf-8"),
    )
    password_matches = verify_password(password, settings.admin_password_hash)
    if not (username_matches and password_matches):
        raise AuthenticationError("Invalid username or password")
    identity = AdminIdentity(subject=settings.admin_username, role=ADMIN_ROLE)
    token, expires_at = create_session_token(
        identity.subject,
        identity.role,
        settings.admin_session_secret,
        settings.admin_session_ttl_seconds,
    )
    return AdminSession(access_token=token, expires_at=expires_at, identity=identity)
