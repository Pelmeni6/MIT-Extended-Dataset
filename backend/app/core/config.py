from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
ROOT_ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "development"
    database_url: str = ""
    cors_origins: str = "http://localhost:3000"
    backend_port: int = Field(default=8000, ge=1, le=65535)
    admin_username: str = ""
    admin_password_hash: str = ""
    admin_session_secret: str = ""
    admin_session_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    raw_storage_dir: str = ""

    @field_validator("cors_origins")
    @classmethod
    def reject_wildcard_cors_origin(cls, value: str) -> str:
        origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        if any("*" in origin for origin in origins):
            raise ValueError(
                "CORS_ORIGINS must list explicit origins; wildcard '*' is not allowed "
                "when credentials are enabled"
            )
        return value

    @field_validator("admin_session_secret")
    @classmethod
    def validate_admin_session_secret(cls, value: str) -> str:
        secret = value.strip()
        if secret and len(secret) < 32:
            raise ValueError("ADMIN_SESSION_SECRET must be at least 32 characters when configured")
        return secret

    @field_validator("admin_password_hash")
    @classmethod
    def validate_admin_password_hash(cls, value: str) -> str:
        password_hash = value.strip()
        if not password_hash:
            return ""
        parts = password_hash.split("$")
        if len(parts) != 3 or parts[0] != "scrypt" or not all(parts[1:]):
            raise ValueError("ADMIN_PASSWORD_HASH must use the scrypt$<salt>$<hash> format")
        return password_hash

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def admin_auth_configured(self) -> bool:
        return bool(
            self.admin_username.strip()
            and self.admin_password_hash.strip()
            and self.admin_session_secret.strip()
        )

    @property
    def raw_storage_path(self) -> Path:
        if self.raw_storage_dir.strip():
            return Path(self.raw_storage_dir).expanduser().resolve()
        return BACKEND_DIR / "var" / "raw_documents"


@lru_cache
def get_settings() -> Settings:
    return Settings()
