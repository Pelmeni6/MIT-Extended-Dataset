import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
SCRYPT_SALT_BYTES = 16
ADMIN_ROLE = "admin"


class TokenError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class AdminIdentity:
    subject: str
    role: str = ADMIN_ROLE


def hash_password(password: str) -> str:
    if not password:
        raise ValueError("Password must not be empty")
    salt = secrets.token_bytes(SCRYPT_SALT_BYTES)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded_hash: str) -> bool:
    parts = encoded_hash.split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False
    try:
        salt = bytes.fromhex(parts[1])
        expected = bytes.fromhex(parts[2])
    except ValueError:
        return False
    if not salt or not expected:
        return False
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=len(expected),
    )
    return hmac.compare_digest(digest, expected)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def create_session_token(
    subject: str,
    role: str,
    secret: str,
    ttl_seconds: int,
    *,
    now: datetime | None = None,
) -> tuple[str, datetime]:
    if not subject.strip():
        raise ValueError("Token subject must not be empty")
    if not secret:
        raise ValueError("Session secret must not be empty")
    issued_at = now or datetime.now(UTC)
    expires_at = issued_at + timedelta(seconds=ttl_seconds)
    payload = {
        "sub": subject,
        "role": role,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    payload_part = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signature = hmac.new(
        secret.encode("utf-8"),
        payload_part.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{payload_part}.{_b64url_encode(signature)}", expires_at


def decode_session_token(
    token: str,
    secret: str,
    *,
    now: datetime | None = None,
) -> AdminIdentity:
    if not secret:
        raise TokenError("Session secret is not configured")
    parts = token.split(".")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise TokenError("Malformed token")
    payload_part, signature_part = parts
    expected_signature = hmac.new(
        secret.encode("utf-8"),
        payload_part.encode("ascii"),
        hashlib.sha256,
    ).digest()
    try:
        provided_signature = _b64url_decode(signature_part)
    except ValueError as exc:
        raise TokenError("Malformed token signature") from exc
    if not hmac.compare_digest(expected_signature, provided_signature):
        raise TokenError("Invalid token signature")
    try:
        payload = json.loads(_b64url_decode(payload_part).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise TokenError("Malformed token payload") from exc
    if not isinstance(payload, dict):
        raise TokenError("Malformed token payload")
    subject = payload.get("sub")
    role = payload.get("role")
    expires = payload.get("exp")
    if not isinstance(subject, str) or not subject.strip():
        raise TokenError("Invalid token subject")
    if not isinstance(role, str) or not role.strip():
        raise TokenError("Invalid token role")
    if not isinstance(expires, int):
        raise TokenError("Invalid token expiry")
    current_timestamp = int((now or datetime.now(UTC)).timestamp())
    if expires <= current_timestamp:
        raise TokenError("Token expired")
    return AdminIdentity(subject=subject, role=role)
