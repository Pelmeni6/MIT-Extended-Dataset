from datetime import datetime
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import ImportItemStatus, ImportRunStatus
from app.verification.policy import EvidenceClass

ImportEntityType = Literal[
    "person",
    "admission_outcome",
    "academic_record",
    "person_activity",
    "achievement",
    "project",
    "research_experience",
]
ExistingPolicy = Literal["skip", "update", "error"]
ImportFormat = Literal["json", "csv"]


def _clean_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


class ImportRequestBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_type: ImportEntityType
    mapping: dict[str, str] = Field(min_length=1, max_length=50)
    source_id: UUID | None = None
    evidence_class: EvidenceClass | None = None
    statement: str | None = Field(default=None, max_length=5000)
    locator: str | None = Field(default=None, max_length=500)
    excerpt: str | None = Field(default=None, max_length=20000)
    idempotency_key: str | None = Field(default=None, max_length=200)
    on_existing: ExistingPolicy = "skip"

    @field_validator("mapping")
    @classmethod
    def clean_mapping(cls, value: dict[str, str]) -> dict[str, str]:
        cleaned: dict[str, str] = {}
        for raw_field, raw_column in value.items():
            field_name = raw_field.strip()
            column_name = raw_column.strip()
            if not field_name or not column_name:
                raise ValueError("mapping field and column names must not be blank")
            cleaned[field_name] = column_name
        return cleaned

    @field_validator("statement", "locator", "excerpt")
    @classmethod
    def clean_claim_text(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)

    @field_validator("idempotency_key")
    @classmethod
    def clean_idempotency_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("idempotency_key must not be blank")
        return stripped

    @model_validator(mode="after")
    def require_related_claim_fields(self) -> Self:
        if self.entity_type != "person":
            if self.source_id is None:
                raise ValueError("source_id is required for this entity_type")
            if self.evidence_class is None:
                raise ValueError("evidence_class is required for this entity_type")
        return self


class JsonImportRequest(ImportRequestBase):
    records: list[dict[str, Any]] = Field(min_length=1, max_length=5000)


class CsvImportRequest(ImportRequestBase):
    csv_text: str = Field(min_length=1, max_length=5_000_000)
    delimiter: str = ","

    @field_validator("delimiter")
    @classmethod
    def validate_delimiter(cls, value: str) -> str:
        if len(value) != 1 or value in {'"', "\r", "\n", "\x00"}:
            raise ValueError("delimiter must be a single non-quote character")
        return value


class ImportRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    import_type: str
    status: ImportRunStatus
    triggered_by: str | None
    parameters: dict[str, object] | None
    summary: dict[str, object] | None
    error_summary: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ImportRunCreateResponse(ImportRunRead):
    replayed: bool = False


class ImportRunListResponse(BaseModel):
    items: list[ImportRunRead]
    total: int
    limit: int
    offset: int


class ImportItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    import_run_id: UUID
    row_number: int | None
    item_reference: str | None
    status: ImportItemStatus
    raw_payload: dict[str, object] | None
    result: dict[str, object] | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class ImportItemListResponse(BaseModel):
    items: list[ImportItemRead]
    total: int
    limit: int
    offset: int
