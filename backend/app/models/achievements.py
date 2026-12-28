import uuid
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Achievement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "achievements"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(title)) > 0",
            name="ck_achievements_title_not_blank",
        ),
        CheckConstraint(
            "year IS NULL OR year BETWEEN 1900 AND 2200",
            name="ck_achievements_year",
        ),
        UniqueConstraint("claim_id", name="uq_achievements_claim_id"),
        Index("ix_achievements_person_id", "person_id"),
        Index("ix_achievements_year", "year"),
        Index("ix_achievements_category", "category"),
        Index("ix_achievements_level", "level"),
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str | None] = mapped_column(String(150), nullable=True)
    competition: Mapped[str | None] = mapped_column(String(500), nullable=True)
    level: Mapped[str | None] = mapped_column(String(150), nullable=True)
    award: Mapped[str | None] = mapped_column(String(300), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class Project(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(title)) > 0",
            name="ck_projects_title_not_blank",
        ),
        CheckConstraint(
            "public_url IS NULL OR public_url ~ '^https?://'",
            name="ck_projects_public_url_http",
        ),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="ck_projects_date_range",
        ),
        UniqueConstraint("claim_id", name="uq_projects_claim_id"),
        Index("ix_projects_person_id", "person_id"),
        Index("ix_projects_technical_area", "technical_area"),
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    technical_area: Mapped[str | None] = mapped_column(String(200), nullable=True)
    technologies: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    public_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    impact: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class ResearchExperience(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "research_experience"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(field)) > 0",
            name="ck_research_experience_field_not_blank",
        ),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="ck_research_experience_date_range",
        ),
        UniqueConstraint("claim_id", name="uq_research_experience_claim_id"),
        Index("ix_research_experience_person_id", "person_id"),
        Index("ix_research_experience_field", "field"),
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("people.id", ondelete="CASCADE"),
        nullable=False,
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
    )
    field: Mapped[str] = mapped_column(String(300), nullable=False)
    role: Mapped[str | None] = mapped_column(String(200), nullable=True)
    publication: Mapped[str | None] = mapped_column(String(500), nullable=True)
    organization: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
