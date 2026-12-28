from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import ClaimType, EvidenceStatus, VerificationStatus
from app.verification.policy import EvidenceClass


class ClaimCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    person_id: UUID
    claim_type: ClaimType
    statement: str | None = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def reject_blank_statement(self) -> Self:
        if self.statement is not None and not self.statement.strip():
            raise ValueError("statement must not be blank")
        return self


class ClaimRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    person_id: UUID
    claim_type: ClaimType
    verification_status: VerificationStatus
    statement: str | None
    created_at: datetime
    updated_at: datetime


class ClaimListResponse(BaseModel):
    items: list[ClaimRead]
    total: int
    limit: int
    offset: int


class EvidenceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: UUID
    evidence_class: EvidenceClass
    locator: str | None = Field(default=None, max_length=500)
    excerpt: str | None = Field(default=None, max_length=20000)

    @model_validator(mode="after")
    def reject_blank_fields(self) -> Self:
        if self.locator is not None and not self.locator.strip():
            raise ValueError("locator must not be blank")
        if self.excerpt is not None and not self.excerpt.strip():
            raise ValueError("excerpt must not be blank")
        return self


class EvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    source_id: UUID
    evidence_class: str | None
    locator: str | None
    excerpt: str | None
    status: EvidenceStatus
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ClaimEvidenceRead(EvidenceRead):
    source_url: str
    source_title: str | None
    source_publisher: str | None
    source_type: str | None
    source_reliability_level: str | None


class ClaimDetailRead(ClaimRead):
    evidence: list[ClaimEvidenceRead]


class EvidenceDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["accept", "reject"]
    reviewer_notes: str | None = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def reject_blank_notes(self) -> Self:
        if self.reviewer_notes is not None and not self.reviewer_notes.strip():
            raise ValueError("reviewer_notes must not be blank")
        return self


class EvidenceDecisionResponse(BaseModel):
    evidence: EvidenceRead
    claim: ClaimRead
