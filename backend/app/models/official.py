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
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Cohort(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "cohorts"
    __table_args__ = (
        CheckConstraint(
            "entry_year BETWEEN 1900 AND 2200",
            name="ck_cohorts_entry_year",
        ),
        UniqueConstraint(
            "institution",
            "entry_year",
            "application_round",
            name="uq_cohorts_institution_year_round",
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_cohorts_source_id", "source_id"),
        Index("ix_cohorts_entry_year", "entry_year"),
    )

    source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    institution: Mapped[str] = mapped_column(String(300), nullable=False)
    entry_year: Mapped[int] = mapped_column(Integer, nullable=False)
    application_round: Mapped[str | None] = mapped_column(String(100), nullable=True)
    label: Mapped[str | None] = mapped_column(String(300), nullable=True)


class AdmissionStatistic(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "admission_statistics"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(metric_name)) > 0",
            name="ck_admission_statistics_metric_name_not_blank",
        ),
        CheckConstraint(
            "char_length(btrim(population_definition)) > 0",
            name="ck_admission_statistics_population_definition_not_blank",
        ),
        Index("ix_admission_statistics_cohort_id", "cohort_id"),
        Index("ix_admission_statistics_source_id", "source_id"),
        Index("ix_admission_statistics_metric_name", "metric_name"),
    )

    cohort_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cohorts.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    metric_name: Mapped[str] = mapped_column(String(200), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(100), nullable=True)
    population_definition: Mapped[str] = mapped_column(Text, nullable=False)
    methodology_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class AcademicDistribution(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "academic_distributions"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(metric_name)) > 0",
            name="ck_academic_distributions_metric_name_not_blank",
        ),
        CheckConstraint(
            "char_length(btrim(range_label)) > 0",
            name="ck_academic_distributions_range_label_not_blank",
        ),
        CheckConstraint(
            "char_length(btrim(population_definition)) > 0",
            name="ck_academic_distributions_population_definition_not_blank",
        ),
        CheckConstraint(
            "count IS NOT NULL OR percentage IS NOT NULL",
            name="ck_academic_distributions_has_value",
        ),
        CheckConstraint(
            "count IS NULL OR count >= 0",
            name="ck_academic_distributions_count_non_negative",
        ),
        CheckConstraint(
            "percentage IS NULL OR (percentage >= 0 AND percentage <= 100)",
            name="ck_academic_distributions_percentage_range",
        ),
        CheckConstraint(
            "range_min IS NULL OR range_max IS NULL OR range_min <= range_max",
            name="ck_academic_distributions_range_order",
        ),
        UniqueConstraint(
            "cohort_id",
            "source_id",
            "metric_name",
            "range_label",
            "metric_version",
            name="uq_academic_distributions_cohort_metric_range",
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_academic_distributions_cohort_id", "cohort_id"),
        Index("ix_academic_distributions_source_id", "source_id"),
        Index("ix_academic_distributions_metric_name", "metric_name"),
    )

    cohort_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cohorts.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    metric_name: Mapped[str] = mapped_column(String(200), nullable=False)
    metric_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    range_label: Mapped[str] = mapped_column(String(200), nullable=False)
    range_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    range_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    percentage: Mapped[Decimal | None] = mapped_column(Numeric(7, 4), nullable=True)
    population_definition: Mapped[str] = mapped_column(Text, nullable=False)
    methodology_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
