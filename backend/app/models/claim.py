import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ClaimType, EvidenceStatus, VerificationStatus, enum_type


class Claim(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "claims"
    __table_args__ = (
        Index("ix_claims_person_id", "person_id"),
        Index("ix_claims_verification_status", "verification_status"),
        Index("ix_claims_claim_type", "claim_type"),
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    claim_type: Mapped[ClaimType] = mapped_column(
        enum_type(ClaimType, "claim_type"),
        nullable=False,
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        enum_type(VerificationStatus, "verification_status"),
        nullable=False,
        default=VerificationStatus.UNCONFIRMED,
        server_default=text("'UNCONFIRMED'"),
    )
    statement: Mapped[str | None] = mapped_column(Text, nullable=True)


class Evidence(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint(
            "(status = 'accepted' AND verified_at IS NOT NULL) OR status <> 'accepted'",
            name="ck_evidence_accepted_requires_verified_at",
        ),
        Index("ix_evidence_claim_id", "claim_id"),
        Index("ix_evidence_source_id", "source_id"),
        Index("ix_evidence_status", "status"),
    )

    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    evidence_class: Mapped[str | None] = mapped_column(String(100), nullable=True)
    locator: Mapped[str | None] = mapped_column(String(500), nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[EvidenceStatus] = mapped_column(
        enum_type(EvidenceStatus, "evidence_status"),
        nullable=False,
        default=EvidenceStatus.PENDING,
        server_default=text("'pending'"),
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
