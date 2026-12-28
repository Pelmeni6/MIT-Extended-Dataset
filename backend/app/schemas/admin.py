import re
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

HTTP_URL_PATTERN = re.compile(r"^https?://[^\s]+$")
CONTENT_HASH_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def _validate_http_url(value: str | None, *, allow_none: bool) -> str | None:
    if value is None:
        if allow_none:
            return None
        raise ValueError("must be an http(s) URL")
    stripped = value.strip()
    if len(stripped) > 2048 or HTTP_URL_PATTERN.fullmatch(stripped) is None:
        raise ValueError("must be an http(s) URL")
    return stripped


def _validate_content_hash(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if CONTENT_HASH_PATTERN.fullmatch(stripped) is None:
        raise ValueError("must be a 64-character lowercase SHA-256 hex digest")
    return stripped


def _validate_aware_datetime(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        raise ValueError("must include a timezone offset")
    return value


class SourceCreate(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    title: str | None = Field(default=None, max_length=500)
    publisher: str | None = Field(default=None, max_length=300)
    source_type: str | None = Field(default=None, max_length=100)
    published_at: datetime | None = None
    accessed_at: datetime | None = None
    reliability_level: str | None = Field(default=None, max_length=100)
    content_hash: str | None = None
    notes: str | None = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        validated = _validate_http_url(value, allow_none=False)
        assert validated is not None
        return validated

    @field_validator("content_hash")
    @classmethod
    def validate_content_hash(cls, value: str | None) -> str | None:
        return _validate_content_hash(value)

    @field_validator("published_at", "accessed_at")
    @classmethod
    def validate_timestamps(cls, value: datetime | None) -> datetime | None:
        return _validate_aware_datetime(value)


class SourceUpdate(BaseModel):
    url: str | None = Field(default=None, max_length=2048)
    title: str | None = Field(default=None, max_length=500)
    publisher: str | None = Field(default=None, max_length=300)
    source_type: str | None = Field(default=None, max_length=100)
    published_at: datetime | None = None
    accessed_at: datetime | None = None
    reliability_level: str | None = Field(default=None, max_length=100)
    content_hash: str | None = None
    notes: str | None = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str | None) -> str:
        validated = _validate_http_url(value, allow_none=False)
        assert validated is not None
        return validated

    @field_validator("content_hash")
    @classmethod
    def validate_content_hash(cls, value: str | None) -> str | None:
        return _validate_content_hash(value)

    @field_validator("published_at", "accessed_at")
    @classmethod
    def validate_timestamps(cls, value: datetime | None) -> datetime | None:
        return _validate_aware_datetime(value)

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    url: str
    title: str | None
    publisher: str | None
    source_type: str | None
    published_at: datetime | None
    accessed_at: datetime | None
    reliability_level: str | None
    content_hash: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class SourceListResponse(BaseModel):
    items: list[SourceRead]
    total: int
    limit: int
    offset: int


class SourceRevisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: UUID
    raw_document_id: UUID | None
    content_hash: str | None
    change_type: str
    changed_at: datetime
    notes: str | None
    created_at: datetime
    updated_at: datetime


class SourceRevisionListResponse(BaseModel):
    items: list[SourceRevisionRead]
    total: int
    limit: int
    offset: int


class RawDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: UUID
    url: str
    content_type: str | None
    content_hash: str
    byte_size: int | None
    fetched_at: datetime
    created_at: datetime
    updated_at: datetime


class SnapshotCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5_000_000)
    content_type: str | None = Field(default=None, max_length=150)
    url: str | None = Field(default=None, max_length=2048)
    fetched_at: datetime | None = None
    notes: str | None = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        return _validate_http_url(value, allow_none=True)

    @field_validator("fetched_at")
    @classmethod
    def validate_fetched_at(cls, value: datetime | None) -> datetime | None:
        return _validate_aware_datetime(value)


class SnapshotResponse(BaseModel):
    raw_document: RawDocumentRead
    revision: SourceRevisionRead
    source: SourceRead


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=1024)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime


class AdminIdentityRead(BaseModel):
    subject: str
    role: str


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor: str
    action: str
    entity_type: str
    entity_id: UUID | None
    before: dict[str, object] | None
    after: dict[str, object] | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogRead]
    total: int
    limit: int
    offset: int
