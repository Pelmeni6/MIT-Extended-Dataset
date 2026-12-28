import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ActivityCategory, enum_type


class Activity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "activities"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(name)) > 0",
            name="ck_activities_name_not_blank",
        ),
        UniqueConstraint("name", name="uq_activities_name"),
        Index("ix_activities_category", "category"),
        Index("ix_activities_domain", "domain"),
    )

    name: Mapped[str] = mapped_column(String(300), nullable=False)
    category: Mapped[ActivityCategory] = mapped_column(
        enum_type(ActivityCategory, "activity_category"),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    domain: Mapped[str | None] = mapped_column(String(150), nullable=True)


class PersonActivity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "person_activities"
    __table_args__ = (
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="ck_person_activities_date_range",
        ),
        CheckConstraint(
            "duration_months IS NULL OR duration_months >= 0",
            name="ck_person_activities_duration_months",
        ),
        CheckConstraint(
            "hours_per_week IS NULL OR (hours_per_week >= 0 AND hours_per_week <= 168)",
            name="ck_person_activities_hours_per_week",
        ),
        UniqueConstraint("claim_id", name="uq_person_activities_claim_id"),
        Index("ix_person_activities_person_id", "person_id"),
        Index("ix_person_activities_activity_id", "activity_id"),
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    activity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("activities.id", ondelete="RESTRICT"),
        nullable=False,
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str | None] = mapped_column(String(200), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hours_per_week: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    contribution: Mapped[str | None] = mapped_column(Text, nullable=True)
    leadership_level: Mapped[str | None] = mapped_column(String(100), nullable=True)
