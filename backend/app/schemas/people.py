from datetime import date, datetime
from decimal import Decimal
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import ActivityCategory, AdmissionStatus
from app.schemas.admin import HTTP_URL_PATTERN
from app.verification.policy import EvidenceClass


def _required_text(value: str | None, *, field: str) -> str:
    if value is None:
        raise ValueError(f"{field} must not be blank")
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field} must not be blank")
    return stripped


def _optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _validate_date_range(start: date | None, end: date | None) -> None:
    if start is not None and end is not None and end < start:
        raise ValueError("end_date must not be earlier than start_date")


class ClaimEvidenceFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: UUID
    evidence_class: EvidenceClass
    statement: str | None = Field(default=None, max_length=5000)
    locator: str | None = Field(default=None, max_length=500)
    excerpt: str | None = Field(default=None, max_length=20000)

    @field_validator("statement", "locator", "excerpt")
    @classmethod
    def clean_claim_text(cls, value: str | None) -> str | None:
        return _optional_text(value)


class PersonCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_identifier: str = Field(min_length=1, max_length=200)
    display_name: str = Field(min_length=1, max_length=300)
    normalized_name: str | None = Field(default=None, max_length=300)
    public_bio: str | None = Field(default=None, max_length=20000)
    country: str | None = Field(default=None, max_length=100)
    region: str | None = Field(default=None, max_length=100)
    school_type: str | None = Field(default=None, max_length=100)

    @field_validator("public_identifier")
    @classmethod
    def validate_public_identifier(cls, value: str) -> str:
        return _required_text(value, field="public_identifier")

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str) -> str:
        return _required_text(value, field="display_name")

    @field_validator("normalized_name", "public_bio", "country", "region", "school_type")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)


class PersonUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_identifier: str | None = Field(default=None, max_length=200)
    display_name: str | None = Field(default=None, max_length=300)
    normalized_name: str | None = Field(default=None, max_length=300)
    public_bio: str | None = Field(default=None, max_length=20000)
    country: str | None = Field(default=None, max_length=100)
    region: str | None = Field(default=None, max_length=100)
    school_type: str | None = Field(default=None, max_length=100)

    @field_validator("public_identifier")
    @classmethod
    def validate_public_identifier(cls, value: str | None) -> str:
        return _required_text(value, field="public_identifier")

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str | None) -> str:
        return _required_text(value, field="display_name")

    @field_validator("normalized_name", "public_bio", "country", "region", "school_type")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class PersonRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    public_identifier: str
    display_name: str
    normalized_name: str | None
    public_bio: str | None
    country: str | None
    region: str | None
    school_type: str | None
    created_at: datetime
    updated_at: datetime


class PersonListResponse(BaseModel):
    items: list[PersonRead]
    total: int
    limit: int
    offset: int


class ActivityCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=300)
    category: ActivityCategory
    description: str | None = Field(default=None, max_length=20000)
    domain: str | None = Field(default=None, max_length=150)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _required_text(value, field="name")

    @field_validator("description", "domain")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)


class ActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    category: ActivityCategory
    description: str | None
    domain: str | None
    created_at: datetime
    updated_at: datetime


class ActivityListResponse(BaseModel):
    items: list[ActivityRead]
    total: int
    limit: int
    offset: int


class AdmissionOutcomeFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    institution: str = Field(max_length=300)
    entry_year: int | None = Field(default=None, ge=1900, le=2200)
    application_round: str | None = Field(default=None, max_length=100)
    admission_status: AdmissionStatus | None = None

    @field_validator("institution")
    @classmethod
    def validate_institution(cls, value: str) -> str:
        return _required_text(value, field="institution")

    @field_validator("application_round")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)


class AdmissionOutcomeCreate(AdmissionOutcomeFields, ClaimEvidenceFields):
    pass


class AdmissionOutcomeImportRow(AdmissionOutcomeFields):
    public_identifier: str = Field(min_length=1, max_length=200)

    @field_validator("public_identifier")
    @classmethod
    def validate_public_identifier(cls, value: str) -> str:
        return _required_text(value, field="public_identifier")


class AdmissionOutcomeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    institution: str | None = Field(default=None, max_length=300)
    entry_year: int | None = Field(default=None, ge=1900, le=2200)
    application_round: str | None = Field(default=None, max_length=100)
    admission_status: AdmissionStatus | None = None

    @field_validator("institution")
    @classmethod
    def validate_institution(cls, value: str | None) -> str:
        return _required_text(value, field="institution")

    @field_validator("application_round")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class AdmissionOutcomeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    person_id: UUID
    claim_id: UUID
    institution: str
    entry_year: int | None
    application_round: str | None
    admission_status: AdmissionStatus | None
    created_at: datetime
    updated_at: datetime


class AcademicRecordFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_year: int | None = Field(default=None, ge=1900, le=2200)
    gpa: Decimal | None = Field(default=None, ge=0, max_digits=5, decimal_places=3)
    gpa_scale: Decimal | None = Field(default=None, gt=0, max_digits=6, decimal_places=3)
    sat_math: int | None = Field(default=None, ge=200, le=800)
    sat_ebrw: int | None = Field(default=None, ge=200, le=800)
    sat_version: str | None = Field(default=None, max_length=50)
    act_composite: int | None = Field(default=None, ge=1, le=36)
    ap_results: list[dict[str, object]] | None = None
    ib_results: list[dict[str, object]] | None = None
    context: dict[str, object] | None = None

    @field_validator("sat_version")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)


ACADEMIC_METRIC_FIELDS = (
    "record_year",
    "gpa",
    "gpa_scale",
    "sat_math",
    "sat_ebrw",
    "sat_version",
    "act_composite",
    "ap_results",
    "ib_results",
    "context",
)


def _has_academic_value(model: BaseModel) -> bool:
    return any(getattr(model, field) is not None for field in ACADEMIC_METRIC_FIELDS)


class AcademicRecordCreate(AcademicRecordFields, ClaimEvidenceFields):
    @model_validator(mode="after")
    def require_academic_value(self) -> Self:
        if not _has_academic_value(self):
            raise ValueError("at least one academic field must be provided")
        return self


class AcademicRecordImportRow(AcademicRecordFields):
    public_identifier: str = Field(min_length=1, max_length=200)

    @field_validator("public_identifier")
    @classmethod
    def validate_public_identifier(cls, value: str) -> str:
        return _required_text(value, field="public_identifier")

    @model_validator(mode="after")
    def require_academic_value(self) -> Self:
        if not _has_academic_value(self):
            raise ValueError("at least one academic field must be provided")
        return self


class AcademicRecordUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_year: int | None = Field(default=None, ge=1900, le=2200)
    gpa: Decimal | None = Field(default=None, ge=0, max_digits=5, decimal_places=3)
    gpa_scale: Decimal | None = Field(default=None, gt=0, max_digits=6, decimal_places=3)
    sat_math: int | None = Field(default=None, ge=200, le=800)
    sat_ebrw: int | None = Field(default=None, ge=200, le=800)
    sat_version: str | None = Field(default=None, max_length=50)
    act_composite: int | None = Field(default=None, ge=1, le=36)
    ap_results: list[dict[str, object]] | None = None
    ib_results: list[dict[str, object]] | None = None
    context: dict[str, object] | None = None

    @field_validator("sat_version")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class AcademicRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    person_id: UUID
    claim_id: UUID
    record_year: int | None
    gpa: Decimal | None
    gpa_scale: Decimal | None
    sat_math: int | None
    sat_ebrw: int | None
    sat_version: str | None
    act_composite: int | None
    ap_results: list[dict[str, object]] | None
    ib_results: list[dict[str, object]] | None
    context: dict[str, object] | None
    created_at: datetime
    updated_at: datetime


class PersonActivityFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    duration_months: int | None = Field(default=None, ge=0)
    hours_per_week: Decimal | None = Field(
        default=None,
        ge=0,
        le=168,
        max_digits=5,
        decimal_places=2,
    )
    contribution: str | None = Field(default=None, max_length=20000)
    leadership_level: str | None = Field(default=None, max_length=100)

    @field_validator("role", "contribution", "leadership_level")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        _validate_date_range(self.start_date, self.end_date)
        return self


class PersonActivityCreate(PersonActivityFields, ClaimEvidenceFields):
    activity_id: UUID


class PersonActivityImportRow(PersonActivityFields):
    public_identifier: str = Field(min_length=1, max_length=200)
    activity_name: str = Field(min_length=1, max_length=300)
    activity_category: ActivityCategory

    @field_validator("public_identifier")
    @classmethod
    def validate_public_identifier(cls, value: str) -> str:
        return _required_text(value, field="public_identifier")

    @field_validator("activity_name")
    @classmethod
    def validate_activity_name(cls, value: str) -> str:
        return _required_text(value, field="activity_name")


class PersonActivityUpdate(PersonActivityFields):
    activity_id: UUID | None = None

    @field_validator("activity_id")
    @classmethod
    def validate_activity_id(cls, value: UUID | None) -> UUID:
        if value is None:
            raise ValueError("activity_id must not be null")
        return value

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class PersonActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    person_id: UUID
    activity_id: UUID
    claim_id: UUID
    role: str | None
    start_date: date | None
    end_date: date | None
    duration_months: int | None
    hours_per_week: Decimal | None
    contribution: str | None
    leadership_level: str | None
    created_at: datetime
    updated_at: datetime


class AchievementFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=500)
    category: str | None = Field(default=None, max_length=150)
    competition: str | None = Field(default=None, max_length=500)
    level: str | None = Field(default=None, max_length=150)
    award: str | None = Field(default=None, max_length=300)
    year: int | None = Field(default=None, ge=1900, le=2200)
    description: str | None = Field(default=None, max_length=20000)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _required_text(value, field="title")

    @field_validator("category", "competition", "level", "award", "description")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)


class AchievementCreate(AchievementFields, ClaimEvidenceFields):
    pass


class AchievementImportRow(AchievementFields):
    public_identifier: str = Field(min_length=1, max_length=200)

    @field_validator("public_identifier")
    @classmethod
    def validate_public_identifier(cls, value: str) -> str:
        return _required_text(value, field="public_identifier")


class AchievementUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=500)
    category: str | None = Field(default=None, max_length=150)
    competition: str | None = Field(default=None, max_length=500)
    level: str | None = Field(default=None, max_length=150)
    award: str | None = Field(default=None, max_length=300)
    year: int | None = Field(default=None, ge=1900, le=2200)
    description: str | None = Field(default=None, max_length=20000)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str:
        return _required_text(value, field="title")

    @field_validator("category", "competition", "level", "award", "description")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class AchievementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    person_id: UUID
    claim_id: UUID
    title: str
    category: str | None
    competition: str | None
    level: str | None
    award: str | None
    year: int | None
    description: str | None
    created_at: datetime
    updated_at: datetime


class ProjectFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=500)
    description: str | None = Field(default=None, max_length=20000)
    technical_area: str | None = Field(default=None, max_length=200)
    technologies: list[str] | None = Field(default=None, max_length=100)
    public_url: str | None = Field(default=None, max_length=2048)
    impact: str | None = Field(default=None, max_length=20000)
    start_date: date | None = None
    end_date: date | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _required_text(value, field="title")

    @field_validator("description", "technical_area", "impact")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)

    @field_validator("public_url")
    @classmethod
    def validate_public_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped or len(stripped) > 2048 or HTTP_URL_PATTERN.fullmatch(stripped) is None:
            raise ValueError("must be an http(s) URL")
        return stripped

    @field_validator("technologies")
    @classmethod
    def clean_technologies(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [item.strip() for item in value]
        if any(not item for item in cleaned):
            raise ValueError("technologies must not contain blank entries")
        return cleaned

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        _validate_date_range(self.start_date, self.end_date)
        return self


class ProjectCreate(ProjectFields, ClaimEvidenceFields):
    pass


class ProjectImportRow(ProjectFields):
    public_identifier: str = Field(min_length=1, max_length=200)

    @field_validator("public_identifier")
    @classmethod
    def validate_public_identifier(cls, value: str) -> str:
        return _required_text(value, field="public_identifier")


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=20000)
    technical_area: str | None = Field(default=None, max_length=200)
    technologies: list[str] | None = Field(default=None, max_length=100)
    public_url: str | None = Field(default=None, max_length=2048)
    impact: str | None = Field(default=None, max_length=20000)
    start_date: date | None = None
    end_date: date | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str:
        return _required_text(value, field="title")

    @field_validator("description", "technical_area", "impact")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)

    @field_validator("public_url")
    @classmethod
    def validate_public_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped or len(stripped) > 2048 or HTTP_URL_PATTERN.fullmatch(stripped) is None:
            raise ValueError("must be an http(s) URL")
        return stripped

    @field_validator("technologies")
    @classmethod
    def clean_technologies(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [item.strip() for item in value]
        if any(not item for item in cleaned):
            raise ValueError("technologies must not contain blank entries")
        return cleaned

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        _validate_date_range(self.start_date, self.end_date)
        return self


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    person_id: UUID
    claim_id: UUID
    title: str
    description: str | None
    technical_area: str | None
    technologies: list[str] | None
    public_url: str | None
    impact: str | None
    start_date: date | None
    end_date: date | None
    created_at: datetime
    updated_at: datetime


class ResearchExperienceFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str = Field(max_length=300)
    role: str | None = Field(default=None, max_length=200)
    publication: str | None = Field(default=None, max_length=500)
    organization: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=20000)
    start_date: date | None = None
    end_date: date | None = None

    @field_validator("field")
    @classmethod
    def validate_field(cls, value: str) -> str:
        return _required_text(value, field="field")

    @field_validator("role", "publication", "organization", "description")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        _validate_date_range(self.start_date, self.end_date)
        return self


class ResearchExperienceCreate(ResearchExperienceFields, ClaimEvidenceFields):
    pass


class ResearchExperienceImportRow(ResearchExperienceFields):
    public_identifier: str = Field(min_length=1, max_length=200)

    @field_validator("public_identifier")
    @classmethod
    def validate_public_identifier(cls, value: str) -> str:
        return _required_text(value, field="public_identifier")


class ResearchExperienceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str | None = Field(default=None, max_length=300)
    role: str | None = Field(default=None, max_length=200)
    publication: str | None = Field(default=None, max_length=500)
    organization: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=20000)
    start_date: date | None = None
    end_date: date | None = None

    @field_validator("field")
    @classmethod
    def validate_field(cls, value: str | None) -> str:
        return _required_text(value, field="field")

    @field_validator("role", "publication", "organization", "description")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        return _optional_text(value)

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        _validate_date_range(self.start_date, self.end_date)
        return self


class ResearchExperienceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    person_id: UUID
    claim_id: UUID
    field: str
    role: str | None
    publication: str | None
    organization: str | None
    description: str | None
    start_date: date | None
    end_date: date | None
    created_at: datetime
    updated_at: datetime


class PersonDetailRead(PersonRead):
    admission_outcomes: list[AdmissionOutcomeRead]
    academic_records: list[AcademicRecordRead]
    person_activities: list[PersonActivityRead]
    achievements: list[AchievementRead]
    projects: list[ProjectRead]
    research_experiences: list[ResearchExperienceRead]
