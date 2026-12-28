import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import AdmissionStatus, enum_type


class Person(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "people"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(public_identifier)) > 0",
            name="ck_people_public_identifier_not_blank",
        ),
        CheckConstraint(
            "char_length(btrim(display_name)) > 0",
            name="ck_people_display_name_not_blank",
        ),
        UniqueConstraint("public_identifier", name="uq_people_public_identifier"),
        Index("ix_people_normalized_name", "normalized_name"),
        Index("ix_people_country", "country"),
        Index("ix_people_region", "region"),
    )

    public_identifier: Mapped[str] = mapped_column(String(200), nullable=False)
    display_name: Mapped[str] = mapped_column(String(300), nullable=False)
    normalized_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    public_bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    school_type: Mapped[str | None] = mapped_column(String(100), nullable=True)


class AdmissionOutcome(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "admission_outcomes"
    __table_args__ = (
        CheckConstraint(
            "entry_year IS NULL OR entry_year BETWEEN 1900 AND 2200",
            name="ck_admission_outcomes_entry_year",
        ),
        UniqueConstraint("claim_id", name="uq_admission_outcomes_claim_id"),
        Index("ix_admission_outcomes_person_id", "person_id"),
        Index("ix_admission_outcomes_entry_year", "entry_year"),
        Index("ix_admission_outcomes_admission_status", "admission_status"),
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
    )
    institution: Mapped[str] = mapped_column(String(300), nullable=False)
    entry_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    application_round: Mapped[str | None] = mapped_column(String(100), nullable=True)
    admission_status: Mapped[AdmissionStatus | None] = mapped_column(
        enum_type(AdmissionStatus, "admission_status"),
        nullable=True,
    )


class AcademicRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "academic_records"
    __table_args__ = (
        CheckConstraint(
            "record_year IS NULL OR record_year BETWEEN 1900 AND 2200",
            name="ck_academic_records_year",
        ),
        CheckConstraint("gpa IS NULL OR gpa >= 0", name="ck_academic_records_gpa_non_negative"),
        CheckConstraint(
            "gpa_scale IS NULL OR gpa_scale > 0",
            name="ck_academic_records_gpa_scale_positive",
        ),
        CheckConstraint(
            "sat_math IS NULL OR sat_math BETWEEN 200 AND 800",
            name="ck_academic_records_sat_math",
        ),
        CheckConstraint(
            "sat_ebrw IS NULL OR sat_ebrw BETWEEN 200 AND 800",
            name="ck_academic_records_sat_ebrw",
        ),
        CheckConstraint(
            "act_composite IS NULL OR act_composite BETWEEN 1 AND 36",
            name="ck_academic_records_act_composite",
        ),
        UniqueConstraint("claim_id", name="uq_academic_records_claim_id"),
        Index("ix_academic_records_person_id", "person_id"),
        Index("ix_academic_records_record_year", "record_year"),
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
    )
    record_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gpa: Mapped[Decimal | None] = mapped_column(Numeric(5, 3), nullable=True)
    gpa_scale: Mapped[Decimal | None] = mapped_column(Numeric(6, 3), nullable=True)
    sat_math: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sat_ebrw: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sat_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    act_composite: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ap_results: Mapped[list[dict[str, object]] | None] = mapped_column(JSONB, nullable=True)
    ib_results: Mapped[list[dict[str, object]] | None] = mapped_column(JSONB, nullable=True)
    context: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
