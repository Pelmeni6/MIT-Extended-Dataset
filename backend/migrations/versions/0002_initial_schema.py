"""initial schema

Revision ID: 0002_initial_schema
Revises: 0001_baseline
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_initial_schema"
down_revision: str | Sequence[str] | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

claim_type = postgresql.ENUM(
    "admission_outcome",
    "academic_record",
    "activity",
    "achievement",
    "project",
    "research_experience",
    name="claim_type",
    create_type=False,
)
verification_status = postgresql.ENUM(
    "VERIFIED",
    "SELF_REPORTED",
    "UNCONFIRMED",
    name="verification_status",
    create_type=False,
)
admission_status = postgresql.ENUM(
    "admitted",
    "enrolled",
    "admitted_and_enrolled",
    name="admission_status",
    create_type=False,
)
evidence_status = postgresql.ENUM(
    "pending",
    "accepted",
    "rejected",
    name="evidence_status",
    create_type=False,
)
activity_category = postgresql.ENUM(
    "Research",
    "STEM",
    "Programming",
    "Olympiads",
    "Entrepreneurship",
    "Leadership",
    "Community Impact",
    "Arts",
    "Sports",
    "Work Experience",
    "Other",
    name="activity_category",
    create_type=False,
)
import_run_status = postgresql.ENUM(
    "pending",
    "running",
    "completed",
    "partial",
    "failed",
    name="import_run_status",
    create_type=False,
)
import_item_status = postgresql.ENUM(
    "pending",
    "imported",
    "skipped",
    "failed",
    name="import_item_status",
    create_type=False,
)
review_queue_status = postgresql.ENUM(
    "pending",
    "in_review",
    "approved",
    "rejected",
    "needs_info",
    name="review_queue_status",
    create_type=False,
)
duplicate_candidate_status = postgresql.ENUM(
    "open",
    "merged",
    "rejected",
    name="duplicate_candidate_status",
    create_type=False,
)

ENUM_TYPES = (
    claim_type,
    verification_status,
    admission_status,
    evidence_status,
    activity_category,
    import_run_status,
    import_item_status,
    review_queue_status,
    duplicate_candidate_status,
)


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in ENUM_TYPES:
        enum_type.create(bind, checkfirst=False)

    op.create_table(
        "sources",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=True),
        sa.Column("publisher", sa.String(length=300), nullable=True),
        sa.Column("source_type", sa.String(length=100), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reliability_level", sa.String(length=100), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("url", name="uq_sources_url"),
        sa.CheckConstraint("url ~ '^https?://'", name="ck_sources_url_http"),
        sa.CheckConstraint(
            "content_hash IS NULL OR content_hash ~ '^[0-9a-f]{64}$'",
            name="ck_sources_content_hash",
        ),
    )
    op.create_index("ix_sources_content_hash", "sources", ["content_hash"])
    op.create_index("ix_sources_publisher", "sources", ["publisher"])
    op.create_index("ix_sources_source_type", "sources", ["source_type"])

    op.create_table(
        "people",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("public_identifier", sa.String(length=200), nullable=False),
        sa.Column("display_name", sa.String(length=300), nullable=False),
        sa.Column("normalized_name", sa.String(length=300), nullable=True),
        sa.Column("public_bio", sa.Text(), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("region", sa.String(length=100), nullable=True),
        sa.Column("school_type", sa.String(length=100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_identifier", name="uq_people_public_identifier"),
        sa.CheckConstraint(
            "char_length(btrim(public_identifier)) > 0",
            name="ck_people_public_identifier_not_blank",
        ),
        sa.CheckConstraint(
            "char_length(btrim(display_name)) > 0",
            name="ck_people_display_name_not_blank",
        ),
    )
    op.create_index("ix_people_normalized_name", "people", ["normalized_name"])
    op.create_index("ix_people_country", "people", ["country"])
    op.create_index("ix_people_region", "people", ["region"])

    op.create_table(
        "activities",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("category", activity_category, nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("domain", sa.String(length=150), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_activities_name"),
        sa.CheckConstraint("char_length(btrim(name)) > 0", name="ck_activities_name_not_blank"),
    )
    op.create_index("ix_activities_category", "activities", ["category"])
    op.create_index("ix_activities_domain", "activities", ["domain"])

    op.create_table(
        "claims",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("claim_type", claim_type, nullable=False),
        sa.Column(
            "verification_status",
            verification_status,
            server_default=sa.text("'UNCONFIRMED'"),
            nullable=False,
        ),
        sa.Column("statement", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["person_id"], ["people.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_claims_person_id", "claims", ["person_id"])
    op.create_index("ix_claims_verification_status", "claims", ["verification_status"])
    op.create_index("ix_claims_claim_type", "claims", ["claim_type"])

    op.create_table(
        "evidence",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("claim_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("evidence_class", sa.String(length=100), nullable=True),
        sa.Column("locator", sa.String(length=500), nullable=True),
        sa.Column("excerpt", sa.Text(), nullable=True),
        sa.Column(
            "status",
            evidence_status,
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "(status = 'accepted' AND verified_at IS NOT NULL) OR status <> 'accepted'",
            name="ck_evidence_accepted_requires_verified_at",
        ),
    )
    op.create_index("ix_evidence_claim_id", "evidence", ["claim_id"])
    op.create_index("ix_evidence_source_id", "evidence", ["source_id"])
    op.create_index("ix_evidence_status", "evidence", ["status"])

    op.create_table(
        "admission_outcomes",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("claim_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("institution", sa.String(length=300), nullable=False),
        sa.Column("entry_year", sa.Integer(), nullable=True),
        sa.Column("application_round", sa.String(length=100), nullable=True),
        sa.Column("admission_status", admission_status, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["person_id"], ["people.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_id", name="uq_admission_outcomes_claim_id"),
        sa.CheckConstraint(
            "entry_year IS NULL OR entry_year BETWEEN 1900 AND 2200",
            name="ck_admission_outcomes_entry_year",
        ),
    )
    op.create_index("ix_admission_outcomes_person_id", "admission_outcomes", ["person_id"])
    op.create_index("ix_admission_outcomes_entry_year", "admission_outcomes", ["entry_year"])
    op.create_index(
        "ix_admission_outcomes_admission_status",
        "admission_outcomes",
        ["admission_status"],
    )

    op.create_table(
        "academic_records",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("claim_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("record_year", sa.Integer(), nullable=True),
        sa.Column("gpa", sa.Numeric(precision=5, scale=3), nullable=True),
        sa.Column("gpa_scale", sa.Numeric(precision=6, scale=3), nullable=True),
        sa.Column("sat_math", sa.Integer(), nullable=True),
        sa.Column("sat_ebrw", sa.Integer(), nullable=True),
        sa.Column("sat_version", sa.String(length=50), nullable=True),
        sa.Column("act_composite", sa.Integer(), nullable=True),
        sa.Column("ap_results", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ib_results", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("context", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["person_id"], ["people.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_id", name="uq_academic_records_claim_id"),
        sa.CheckConstraint(
            "record_year IS NULL OR record_year BETWEEN 1900 AND 2200",
            name="ck_academic_records_year",
        ),
        sa.CheckConstraint("gpa IS NULL OR gpa >= 0", name="ck_academic_records_gpa_non_negative"),
        sa.CheckConstraint(
            "gpa_scale IS NULL OR gpa_scale > 0",
            name="ck_academic_records_gpa_scale_positive",
        ),
        sa.CheckConstraint(
            "sat_math IS NULL OR sat_math BETWEEN 200 AND 800",
            name="ck_academic_records_sat_math",
        ),
        sa.CheckConstraint(
            "sat_ebrw IS NULL OR sat_ebrw BETWEEN 200 AND 800",
            name="ck_academic_records_sat_ebrw",
        ),
        sa.CheckConstraint(
            "act_composite IS NULL OR act_composite BETWEEN 1 AND 36",
            name="ck_academic_records_act_composite",
        ),
    )
    op.create_index("ix_academic_records_person_id", "academic_records", ["person_id"])
    op.create_index("ix_academic_records_record_year", "academic_records", ["record_year"])

    op.create_table(
        "person_activities",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("activity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("claim_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=200), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("duration_months", sa.Integer(), nullable=True),
        sa.Column("hours_per_week", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("contribution", sa.Text(), nullable=True),
        sa.Column("leadership_level", sa.String(length=100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["person_id"], ["people.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["activity_id"], ["activities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_id", name="uq_person_activities_claim_id"),
        sa.CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="ck_person_activities_date_range",
        ),
        sa.CheckConstraint(
            "duration_months IS NULL OR duration_months >= 0",
            name="ck_person_activities_duration_months",
        ),
        sa.CheckConstraint(
            "hours_per_week IS NULL OR (hours_per_week >= 0 AND hours_per_week <= 168)",
            name="ck_person_activities_hours_per_week",
        ),
    )
    op.create_index("ix_person_activities_person_id", "person_activities", ["person_id"])
    op.create_index("ix_person_activities_activity_id", "person_activities", ["activity_id"])

    op.create_table(
        "achievements",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("claim_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("category", sa.String(length=150), nullable=True),
        sa.Column("competition", sa.String(length=500), nullable=True),
        sa.Column("level", sa.String(length=150), nullable=True),
        sa.Column("award", sa.String(length=300), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["person_id"], ["people.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_id", name="uq_achievements_claim_id"),
        sa.CheckConstraint("char_length(btrim(title)) > 0", name="ck_achievements_title_not_blank"),
        sa.CheckConstraint(
            "year IS NULL OR year BETWEEN 1900 AND 2200", name="ck_achievements_year"
        ),
    )
    op.create_index("ix_achievements_person_id", "achievements", ["person_id"])
    op.create_index("ix_achievements_year", "achievements", ["year"])
    op.create_index("ix_achievements_category", "achievements", ["category"])
    op.create_index("ix_achievements_level", "achievements", ["level"])

    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("claim_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("technical_area", sa.String(length=200), nullable=True),
        sa.Column("technologies", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("public_url", sa.String(length=2048), nullable=True),
        sa.Column("impact", sa.Text(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["person_id"], ["people.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_id", name="uq_projects_claim_id"),
        sa.CheckConstraint("char_length(btrim(title)) > 0", name="ck_projects_title_not_blank"),
        sa.CheckConstraint(
            "public_url IS NULL OR public_url ~ '^https?://'",
            name="ck_projects_public_url_http",
        ),
        sa.CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="ck_projects_date_range",
        ),
    )
    op.create_index("ix_projects_person_id", "projects", ["person_id"])
    op.create_index("ix_projects_technical_area", "projects", ["technical_area"])

    op.create_table(
        "research_experience",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("person_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("claim_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("field", sa.String(length=300), nullable=False),
        sa.Column("role", sa.String(length=200), nullable=True),
        sa.Column("publication", sa.String(length=500), nullable=True),
        sa.Column("organization", sa.String(length=500), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["person_id"], ["people.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_id", name="uq_research_experience_claim_id"),
        sa.CheckConstraint(
            "char_length(btrim(field)) > 0",
            name="ck_research_experience_field_not_blank",
        ),
        sa.CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="ck_research_experience_date_range",
        ),
    )
    op.create_index("ix_research_experience_person_id", "research_experience", ["person_id"])
    op.create_index("ix_research_experience_field", "research_experience", ["field"])

    op.create_table(
        "cohorts",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("institution", sa.String(length=300), nullable=False),
        sa.Column("entry_year", sa.Integer(), nullable=False),
        sa.Column("application_round", sa.String(length=100), nullable=True),
        sa.Column("label", sa.String(length=300), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "institution",
            "entry_year",
            "application_round",
            name="uq_cohorts_institution_year_round",
            postgresql_nulls_not_distinct=True,
        ),
        sa.CheckConstraint("entry_year BETWEEN 1900 AND 2200", name="ck_cohorts_entry_year"),
    )
    op.create_index("ix_cohorts_source_id", "cohorts", ["source_id"])
    op.create_index("ix_cohorts_entry_year", "cohorts", ["entry_year"])

    op.create_table(
        "admission_statistics",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("cohort_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("metric_name", sa.String(length=200), nullable=False),
        sa.Column("value", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("unit", sa.String(length=100), nullable=True),
        sa.Column("population_definition", sa.Text(), nullable=False),
        sa.Column("methodology_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["cohort_id"], ["cohorts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "char_length(btrim(metric_name)) > 0",
            name="ck_admission_statistics_metric_name_not_blank",
        ),
        sa.CheckConstraint(
            "char_length(btrim(population_definition)) > 0",
            name="ck_admission_statistics_population_definition_not_blank",
        ),
    )
    op.create_index("ix_admission_statistics_cohort_id", "admission_statistics", ["cohort_id"])
    op.create_index("ix_admission_statistics_source_id", "admission_statistics", ["source_id"])
    op.create_index("ix_admission_statistics_metric_name", "admission_statistics", ["metric_name"])

    op.create_table(
        "academic_distributions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("cohort_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("metric_name", sa.String(length=200), nullable=False),
        sa.Column("metric_version", sa.String(length=100), nullable=True),
        sa.Column("range_label", sa.String(length=200), nullable=False),
        sa.Column("range_min", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("range_max", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("count", sa.Integer(), nullable=True),
        sa.Column("percentage", sa.Numeric(precision=7, scale=4), nullable=True),
        sa.Column("population_definition", sa.Text(), nullable=False),
        sa.Column("methodology_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["cohort_id"], ["cohorts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "cohort_id",
            "source_id",
            "metric_name",
            "range_label",
            "metric_version",
            name="uq_academic_distributions_cohort_metric_range",
            postgresql_nulls_not_distinct=True,
        ),
        sa.CheckConstraint(
            "char_length(btrim(metric_name)) > 0",
            name="ck_academic_distributions_metric_name_not_blank",
        ),
        sa.CheckConstraint(
            "char_length(btrim(range_label)) > 0",
            name="ck_academic_distributions_range_label_not_blank",
        ),
        sa.CheckConstraint(
            "char_length(btrim(population_definition)) > 0",
            name="ck_academic_distributions_population_definition_not_blank",
        ),
        sa.CheckConstraint(
            "count IS NOT NULL OR percentage IS NOT NULL",
            name="ck_academic_distributions_has_value",
        ),
        sa.CheckConstraint(
            "count IS NULL OR count >= 0",
            name="ck_academic_distributions_count_non_negative",
        ),
        sa.CheckConstraint(
            "percentage IS NULL OR (percentage >= 0 AND percentage <= 100)",
            name="ck_academic_distributions_percentage_range",
        ),
        sa.CheckConstraint(
            "range_min IS NULL OR range_max IS NULL OR range_min <= range_max",
            name="ck_academic_distributions_range_order",
        ),
    )
    op.create_index("ix_academic_distributions_cohort_id", "academic_distributions", ["cohort_id"])
    op.create_index("ix_academic_distributions_source_id", "academic_distributions", ["source_id"])
    op.create_index(
        "ix_academic_distributions_metric_name",
        "academic_distributions",
        ["metric_name"],
    )

    op.create_table(
        "raw_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("content_type", sa.String(length=150), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("storage_path", sa.String(length=1024), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("url ~ '^https?://'", name="ck_raw_documents_url_http"),
        sa.CheckConstraint(
            "content_hash ~ '^[0-9a-f]{64}$'",
            name="ck_raw_documents_content_hash",
        ),
        sa.CheckConstraint(
            "byte_size IS NULL OR byte_size >= 0",
            name="ck_raw_documents_byte_size",
        ),
    )
    op.create_index("ix_raw_documents_source_id", "raw_documents", ["source_id"])
    op.create_index("ix_raw_documents_content_hash", "raw_documents", ["content_hash"])

    op.create_table(
        "source_revisions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("raw_document_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("change_type", sa.String(length=100), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["raw_document_id"], ["raw_documents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "content_hash IS NULL OR content_hash ~ '^[0-9a-f]{64}$'",
            name="ck_source_revisions_content_hash",
        ),
    )
    op.create_index("ix_source_revisions_source_id", "source_revisions", ["source_id"])
    op.create_index("ix_source_revisions_changed_at", "source_revisions", ["changed_at"])

    op.create_table(
        "import_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("import_type", sa.String(length=100), nullable=False),
        sa.Column(
            "status",
            import_run_status,
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("triggered_by", sa.String(length=200), nullable=True),
        sa.Column("parameters", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "finished_at IS NULL OR started_at IS NULL OR finished_at >= started_at",
            name="ck_import_runs_time_range",
        ),
    )
    op.create_index("ix_import_runs_status", "import_runs", ["status"])
    op.create_index("ix_import_runs_import_type", "import_runs", ["import_type"])

    op.create_table(
        "import_items",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("import_run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=True),
        sa.Column("item_reference", sa.String(length=500), nullable=True),
        sa.Column(
            "status",
            import_item_status,
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["import_run_id"], ["import_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "row_number IS NULL OR row_number >= 0",
            name="ck_import_items_row_number",
        ),
    )
    op.create_index("ix_import_items_import_run_id", "import_items", ["import_run_id"])
    op.create_index("ix_import_items_status", "import_items", ["status"])

    op.create_table(
        "duplicate_candidates",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "entity_type", sa.String(length=50), server_default=sa.text("'person'"), nullable=False
        ),
        sa.Column("primary_entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("candidate_entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=4), nullable=True),
        sa.Column("reasons", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "status",
            duplicate_candidate_status,
            server_default=sa.text("'open'"),
            nullable=False,
        ),
        sa.Column("decision", sa.Text(), nullable=True),
        sa.Column("decided_by", sa.String(length=200), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "entity_type",
            "primary_entity_id",
            "candidate_entity_id",
            name="uq_duplicate_candidates_pair",
        ),
        sa.CheckConstraint(
            "primary_entity_id <> candidate_entity_id",
            name="ck_duplicate_candidates_distinct_entities",
        ),
        sa.CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 1)",
            name="ck_duplicate_candidates_score_range",
        ),
        sa.CheckConstraint(
            "(status IN ('merged', 'rejected') AND decided_at IS NOT NULL) OR status = 'open'",
            name="ck_duplicate_candidates_decided_at",
        ),
    )
    op.create_index("ix_duplicate_candidates_status", "duplicate_candidates", ["status"])
    op.create_index(
        "ix_duplicate_candidates_primary_entity_id",
        "duplicate_candidates",
        ["primary_entity_id"],
    )
    op.create_index(
        "ix_duplicate_candidates_candidate_entity_id",
        "duplicate_candidates",
        ["candidate_entity_id"],
    )

    op.create_table(
        "review_queue_items",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("item_type", sa.String(length=50), nullable=False),
        sa.Column("claim_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("evidence_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("duplicate_candidate_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "status",
            review_queue_status,
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("priority", sa.Integer(), server_default=sa.text("3"), nullable=False),
        sa.Column("assignee", sa.String(length=200), nullable=True),
        sa.Column("decision", sa.Text(), nullable=True),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["duplicate_candidate_id"],
            ["duplicate_candidates.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "item_type IN ('claim', 'evidence', 'duplicate')",
            name="ck_review_queue_items_item_type",
        ),
        sa.CheckConstraint(
            "priority BETWEEN 1 AND 5",
            name="ck_review_queue_items_priority",
        ),
        sa.CheckConstraint(
            "(status IN ('approved', 'rejected') AND resolved_at IS NOT NULL) "
            "OR status NOT IN ('approved', 'rejected')",
            name="ck_review_queue_items_resolved_at",
        ),
    )
    op.create_index("ix_review_queue_items_status", "review_queue_items", ["status"])
    op.create_index("ix_review_queue_items_priority", "review_queue_items", ["priority"])
    op.create_index("ix_review_queue_items_assignee", "review_queue_items", ["assignee"])
    op.create_index("ix_review_queue_items_claim_id", "review_queue_items", ["claim_id"])
    op.create_index("ix_review_queue_items_evidence_id", "review_queue_items", ["evidence_id"])

    op.create_table(
        "data_provenance",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("import_run_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("import_item_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("raw_document_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("claim_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("evidence_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("cohort_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("admission_statistic_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("academic_distribution_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("extraction_method", sa.String(length=150), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["import_run_id"], ["import_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["import_item_id"], ["import_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["raw_document_id"], ["raw_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["cohort_id"], ["cohorts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["admission_statistic_id"],
            ["admission_statistics.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["academic_distribution_id"],
            ["academic_distributions.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_data_provenance_import_run_id", "data_provenance", ["import_run_id"])
    op.create_index("ix_data_provenance_import_item_id", "data_provenance", ["import_item_id"])
    op.create_index("ix_data_provenance_raw_document_id", "data_provenance", ["raw_document_id"])
    op.create_index("ix_data_provenance_source_id", "data_provenance", ["source_id"])
    op.create_index("ix_data_provenance_claim_id", "data_provenance", ["claim_id"])
    op.create_index("ix_data_provenance_evidence_id", "data_provenance", ["evidence_id"])
    op.create_index("ix_data_provenance_cohort_id", "data_provenance", ["cohort_id"])
    op.create_index(
        "ix_data_provenance_statistic_id", "data_provenance", ["admission_statistic_id"]
    )
    op.create_index(
        "ix_data_provenance_distribution_id",
        "data_provenance",
        ["academic_distribution_id"],
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("actor", sa.String(length=200), nullable=False),
        sa.Column("action", sa.String(length=200), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("before", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("char_length(btrim(actor)) > 0", name="ck_audit_logs_actor_not_blank"),
        sa.CheckConstraint("char_length(btrim(action)) > 0", name="ck_audit_logs_action_not_blank"),
    )
    op.create_index(
        "ix_audit_logs_entity_type_entity_id", "audit_logs", ["entity_type", "entity_id"]
    )
    op.create_index("ix_audit_logs_actor", "audit_logs", ["actor"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("data_provenance")
    op.drop_table("review_queue_items")
    op.drop_table("duplicate_candidates")
    op.drop_table("import_items")
    op.drop_table("import_runs")
    op.drop_table("source_revisions")
    op.drop_table("raw_documents")
    op.drop_table("academic_distributions")
    op.drop_table("admission_statistics")
    op.drop_table("cohorts")
    op.drop_table("research_experience")
    op.drop_table("projects")
    op.drop_table("achievements")
    op.drop_table("person_activities")
    op.drop_table("academic_records")
    op.drop_table("admission_outcomes")
    op.drop_table("evidence")
    op.drop_table("claims")
    op.drop_table("activities")
    op.drop_table("people")
    op.drop_table("sources")

    bind = op.get_bind()
    for enum_type in reversed(ENUM_TYPES):
        enum_type.drop(bind, checkfirst=False)
