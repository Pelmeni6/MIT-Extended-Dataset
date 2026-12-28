from sqlalchemy import Uuid

from app.models import (
    ActivityCategory,
    AdmissionStatus,
    Base,
    ClaimType,
    VerificationStatus,
)


def test_spec_enums_have_expected_values() -> None:
    assert {status.value for status in VerificationStatus} == {
        "VERIFIED",
        "SELF_REPORTED",
        "UNCONFIRMED",
    }
    assert {status.value for status in AdmissionStatus} == {
        "admitted",
        "enrolled",
        "admitted_and_enrolled",
    }
    assert {category.value for category in ActivityCategory} == {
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
    }
    assert {claim_type.value for claim_type in ClaimType} == {
        "admission_outcome",
        "academic_record",
        "activity",
        "achievement",
        "project",
        "research_experience",
    }


def test_all_tables_have_uuid_primary_keys() -> None:
    for table in Base.metadata.sorted_tables:
        primary_keys = list(table.primary_key.columns)
        assert len(primary_keys) == 1, table.name
        assert isinstance(primary_keys[0].type, Uuid), table.name


def test_audit_log_is_append_only_shape() -> None:
    audit_columns = set(Base.metadata.tables["audit_logs"].columns.keys())
    assert "created_at" in audit_columns
    assert "updated_at" not in audit_columns


def test_claim_and_evidence_relationship_shape() -> None:
    evidence_columns = Base.metadata.tables["evidence"].columns
    assert "claim_id" in evidence_columns
    assert "source_id" in evidence_columns
    assert "reviewer_notes" in evidence_columns
    assert "evidence_id" not in Base.metadata.tables["claims"].columns
