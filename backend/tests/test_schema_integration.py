from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Engine, func, inspect, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AcademicDistribution,
    AcademicRecord,
    Achievement,
    Activity,
    ActivityCategory,
    AdmissionOutcome,
    AdmissionStatistic,
    AdmissionStatus,
    AuditLog,
    Base,
    Claim,
    ClaimType,
    Cohort,
    DataProvenance,
    DuplicateCandidate,
    Evidence,
    EvidenceStatus,
    ImportItem,
    ImportItemStatus,
    ImportRun,
    ImportRunStatus,
    Person,
    PersonActivity,
    Project,
    RawDocument,
    ResearchExperience,
    ReviewQueueItem,
    ReviewQueueStatus,
    Source,
    SourceRevision,
    VerificationStatus,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]


def run_alembic(monkeypatch: pytest.MonkeyPatch, database_url: str, action: str) -> None:
    monkeypatch.setenv("DATABASE_URL", database_url)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    if action == "upgrade":
        command.upgrade(config, "head")
    elif action == "downgrade":
        command.downgrade(config, "0001_baseline")
    else:
        raise ValueError(f"Unsupported Alembic action: {action}")


EXPECTED_TABLES = {
    "academic_distributions",
    "academic_records",
    "achievements",
    "activities",
    "admission_outcomes",
    "admission_statistics",
    "audit_logs",
    "claims",
    "cohorts",
    "data_provenance",
    "duplicate_candidates",
    "evidence",
    "import_items",
    "import_runs",
    "people",
    "person_activities",
    "projects",
    "raw_documents",
    "research_experience",
    "review_queue_items",
    "source_revisions",
    "sources",
}


def add_source(
    session: Session,
    suffix: str = "1",
    *,
    url: str | None = None,
    content_hash: str | None = "a" * 64,
) -> Source:
    source = Source(
        url=url or f"https://example.test/synthetic-source-{suffix}",
        title="SYNTHETIC TEST SOURCE",
        publisher="SYNTHETIC TEST PUBLISHER",
        source_type="synthetic_test",
        content_hash=content_hash,
    )
    session.add(source)
    session.flush()
    return source


def add_person(session: Session, suffix: str = "1") -> Person:
    person = Person(
        public_identifier=f"synthetic-test-person-{suffix}",
        display_name=f"SYNTHETIC TEST PERSON {suffix}",
        normalized_name=f"synthetic test person {suffix}",
    )
    session.add(person)
    session.flush()
    return person


def add_claim(
    session: Session,
    person: Person,
    claim_type: ClaimType = ClaimType.ACTIVITY,
) -> Claim:
    claim = Claim(
        person_id=person.id,
        claim_type=claim_type,
    )
    session.add(claim)
    session.flush()
    return claim


def add_evidence(
    session: Session,
    claim: Claim,
    source: Source,
    *,
    status: EvidenceStatus = EvidenceStatus.PENDING,
    verified_at: datetime | None = None,
    reviewer_notes: str | None = None,
) -> Evidence:
    evidence = Evidence(
        claim_id=claim.id,
        source_id=source.id,
        evidence_class="synthetic_test_evidence",
        locator="synthetic-locator",
        excerpt="SYNTHETIC TEST EXCERPT",
        status=status,
        verified_at=verified_at,
        reviewer_notes=reviewer_notes,
    )
    session.add(evidence)
    session.flush()
    return evidence


def test_migrated_schema_matches_models(db_engine: Engine) -> None:
    with db_engine.connect() as connection:
        context = MigrationContext.configure(connection)
        differences = compare_metadata(context, Base.metadata)

    assert differences == []


def test_migration_downgrade_and_reupgrade(
    monkeypatch: pytest.MonkeyPatch,
    migrated_database_url: str,
    db_engine: Engine,
) -> None:
    run_alembic(monkeypatch, migrated_database_url, "downgrade")

    with db_engine.connect() as connection:
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        tables = set(inspect(connection).get_table_names())
        enum_count = connection.execute(
            text("SELECT count(*) FROM pg_type WHERE typname = 'verification_status'")
        ).scalar_one()
    assert version == "0001_baseline"
    assert tables == {"alembic_version"}
    assert enum_count == 0

    run_alembic(monkeypatch, migrated_database_url, "upgrade")

    with db_engine.connect() as connection:
        tables = set(inspect(connection).get_table_names())
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert tables == EXPECTED_TABLES | {"alembic_version"}
    assert version == "0002_initial_schema"


def test_factual_tables_use_claims_not_single_evidence_id() -> None:
    factual_tables = {
        "admission_outcomes",
        "academic_records",
        "person_activities",
        "achievements",
        "projects",
        "research_experience",
    }
    for table_name in factual_tables:
        columns = set(Base.metadata.tables[table_name].columns.keys())
        assert "claim_id" in columns
        assert "evidence_id" not in columns
        assert "source_id" not in columns

    official_tables = {"cohorts", "admission_statistics", "academic_distributions"}
    for table_name in official_tables:
        columns = set(Base.metadata.tables[table_name].columns.keys())
        assert "source_id" in columns
        assert "claim_id" not in columns


def test_person_defaults_timestamps_and_nullable_fields(db_session: Session) -> None:
    person = add_person(db_session, "defaults")
    db_session.commit()
    db_session.expire_all()

    stored = db_session.get(Person, person.id)
    assert stored is not None
    assert isinstance(stored.id, UUID)
    assert stored.created_at is not None
    assert stored.updated_at is not None
    assert stored.public_bio is None
    assert stored.country is None
    assert stored.region is None
    assert stored.school_type is None


def test_person_identifier_unique_and_display_name_required(db_session: Session) -> None:
    add_person(db_session, "duplicate")
    db_session.commit()

    duplicate = Person(
        public_identifier="synthetic-test-person-duplicate",
        display_name="SYNTHETIC TEST PERSON DUPLICATE",
    )
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    blank_name = Person(
        public_identifier="synthetic-test-person-blank-name",
        display_name="   ",
    )
    db_session.add(blank_name)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_source_url_and_hash_constraints(db_session: Session) -> None:
    source = add_source(db_session, "valid", content_hash=None)
    db_session.commit()
    db_session.refresh(source)
    assert source.title == "SYNTHETIC TEST SOURCE"

    bad_url = Source(url="ftp://example.test/not-http", title="SYNTHETIC TEST SOURCE")
    db_session.add(bad_url)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_hash = Source(
        url="https://example.test/synthetic-bad-hash",
        content_hash="not-a-sha256",
    )
    db_session.add(bad_hash)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    duplicate_url = Source(url="https://example.test/synthetic-source-valid")
    db_session.add(duplicate_url)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_claim_default_status_and_evidence_supports_multiple_sources(
    db_session: Session,
) -> None:
    person = add_person(db_session, "claims")
    claim = add_claim(db_session, person, ClaimType.ACHIEVEMENT)
    source_a = add_source(db_session, "claims-a")
    source_b = add_source(db_session, "claims-b")
    evidence_a = add_evidence(
        db_session,
        claim,
        source_a,
        status=EvidenceStatus.ACCEPTED,
        verified_at=datetime.now(UTC),
        reviewer_notes="SYNTHETIC INTERNAL REVIEW NOTE A",
    )
    evidence_b = add_evidence(
        db_session,
        claim,
        source_b,
        status=EvidenceStatus.PENDING,
    )
    db_session.commit()
    db_session.expire_all()

    stored_claim = db_session.get(Claim, claim.id)
    assert stored_claim is not None
    assert stored_claim.verification_status is VerificationStatus.UNCONFIRMED
    assert stored_claim.created_at is not None

    evidences = list(db_session.scalars(select(Evidence).where(Evidence.claim_id == claim.id)))
    assert {item.id for item in evidences} == {evidence_a.id, evidence_b.id}
    assert len({item.source_id for item in evidences}) == 2
    stored_evidence_a = db_session.get(Evidence, evidence_a.id)
    assert stored_evidence_a is not None
    assert stored_evidence_a.reviewer_notes == "SYNTHETIC INTERNAL REVIEW NOTE A"
    assert db_session.get(Evidence, evidence_b.id) is not None


def test_evidence_accepted_requires_verified_at(db_session: Session) -> None:
    person = add_person(db_session, "evidence-check")
    claim = add_claim(db_session, person, ClaimType.ACHIEVEMENT)
    source = add_source(db_session, "evidence-check")
    db_session.commit()

    accepted_without_time = Evidence(
        claim_id=claim.id,
        source_id=source.id,
        status=EvidenceStatus.ACCEPTED,
    )
    db_session.add(accepted_without_time)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    accepted_with_time = Evidence(
        claim_id=claim.id,
        source_id=source.id,
        status=EvidenceStatus.ACCEPTED,
        verified_at=datetime.now(UTC),
    )
    rejected = Evidence(
        claim_id=claim.id,
        source_id=source.id,
        status=EvidenceStatus.REJECTED,
    )
    db_session.add_all([accepted_with_time, rejected])
    db_session.commit()
    assert db_session.get(Evidence, rejected.id) is not None


def test_claim_delete_cascades_evidence_and_source_delete_is_restricted(
    db_session: Session,
) -> None:
    person = add_person(db_session, "cascade")
    claim = add_claim(db_session, person)
    source = add_source(db_session, "cascade")
    evidence = add_evidence(db_session, claim, source)
    evidence_id = evidence.id
    source_id = source.id
    db_session.commit()

    db_session.delete(claim)
    db_session.commit()
    assert db_session.get(Evidence, evidence_id) is None
    assert db_session.get(Source, source_id) is not None

    claim_2 = add_claim(db_session, person)
    add_evidence(db_session, claim_2, source)
    db_session.commit()

    db_session.delete(source)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_admission_outcomes_statuses_are_distinct_and_nullable(db_session: Session) -> None:
    person = add_person(db_session, "admissions")
    outcomes = []
    for status in [
        AdmissionStatus.ADMITTED,
        AdmissionStatus.ENROLLED,
        AdmissionStatus.ADMITTED_AND_ENROLLED,
        None,
    ]:
        claim = add_claim(db_session, person, ClaimType.ADMISSION_OUTCOME)
        outcome = AdmissionOutcome(
            person_id=person.id,
            claim_id=claim.id,
            institution="MIT",
            entry_year=2025,
            admission_status=status,
        )
        db_session.add(outcome)
        outcomes.append(outcome)
    db_session.commit()
    db_session.expire_all()

    stored_statuses = []
    for outcome in outcomes:
        stored_outcome = db_session.get(AdmissionOutcome, outcome.id)
        assert stored_outcome is not None
        stored_statuses.append(stored_outcome.admission_status)
    assert stored_statuses == [
        AdmissionStatus.ADMITTED,
        AdmissionStatus.ENROLLED,
        AdmissionStatus.ADMITTED_AND_ENROLLED,
        None,
    ]
    admitted_count = db_session.scalar(
        select(func.count())
        .select_from(AdmissionOutcome)
        .where(AdmissionOutcome.admission_status == AdmissionStatus.ADMITTED)
    )
    assert admitted_count == 1


def test_admission_outcome_constraints_and_cascade(db_session: Session) -> None:
    person = add_person(db_session, "outcomes")
    claim = add_claim(db_session, person, ClaimType.ADMISSION_OUTCOME)
    outcome = AdmissionOutcome(
        person_id=person.id,
        claim_id=claim.id,
        institution="MIT",
        entry_year=2025,
        admission_status=AdmissionStatus.ENROLLED,
    )
    db_session.add(outcome)
    db_session.commit()
    outcome_id = outcome.id

    duplicate_claim_outcome = AdmissionOutcome(
        person_id=person.id,
        claim_id=claim.id,
        institution="MIT",
    )
    db_session.add(duplicate_claim_outcome)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_year_claim = add_claim(db_session, person, ClaimType.ADMISSION_OUTCOME)
    db_session.add(
        AdmissionOutcome(
            person_id=person.id,
            claim_id=bad_year_claim.id,
            institution="MIT",
            entry_year=1800,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    with pytest.raises(DBAPIError):
        db_session.execute(
            text("UPDATE admission_outcomes SET admission_status = 'maybe' WHERE id = :id"),
            {"id": outcome_id},
        )
    db_session.rollback()

    db_session.delete(person)
    db_session.commit()
    assert db_session.get(AdmissionOutcome, outcome_id) is None


def test_academic_records_allow_nullable_metrics_and_scales(db_session: Session) -> None:
    person = add_person(db_session, "academic")
    empty_claim = add_claim(db_session, person, ClaimType.ACADEMIC_RECORD)
    empty_record = AcademicRecord(person_id=person.id, claim_id=empty_claim.id)
    db_session.add(empty_record)
    db_session.commit()
    db_session.expire_all()

    stored_empty = db_session.get(AcademicRecord, empty_record.id)
    assert stored_empty is not None
    assert stored_empty.record_year is None
    assert stored_empty.gpa is None
    assert stored_empty.gpa_scale is None
    assert stored_empty.sat_math is None
    assert stored_empty.sat_ebrw is None
    assert stored_empty.act_composite is None
    assert stored_empty.ap_results is None

    full_claim = add_claim(db_session, person, ClaimType.ACADEMIC_RECORD)
    full_record = AcademicRecord(
        person_id=person.id,
        claim_id=full_claim.id,
        record_year=2025,
        gpa=Decimal("3.950"),
        gpa_scale=Decimal("4.000"),
        sat_math=800,
        sat_ebrw=750,
        sat_version="SYNTHETIC-SAT-VERSION",
        act_composite=36,
        ap_results=[{"subject": "SYNTHETIC TEST SUBJECT", "score": 5}],
        ib_results=[{"subject": "SYNTHETIC TEST SUBJECT", "score": 7}],
        context={"synthetic_test": True, "scale": "4.0"},
    )
    db_session.add(full_record)
    db_session.commit()
    db_session.expire_all()

    stored = db_session.get(AcademicRecord, full_record.id)
    assert stored is not None
    assert stored.gpa == Decimal("3.950")
    assert stored.gpa_scale == Decimal("4.000")
    assert stored.sat_math == 800
    assert stored.context == {"synthetic_test": True, "scale": "4.0"}

    duplicate_claim_record = AcademicRecord(person_id=person.id, claim_id=full_claim.id)
    db_session.add(duplicate_claim_record)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("record_year", 1800),
        ("gpa", Decimal("-1")),
        ("gpa_scale", Decimal("0")),
        ("sat_math", 199),
        ("sat_math", 801),
        ("sat_ebrw", 199),
        ("sat_ebrw", 801),
        ("act_composite", 0),
        ("act_composite", 37),
    ],
)
def test_academic_record_range_constraints(
    db_session: Session,
    field: str,
    value: object,
) -> None:
    person = add_person(db_session, f"academic-{field}-{value}")
    db_session.commit()
    claim = add_claim(db_session, person, ClaimType.ACADEMIC_RECORD)
    record = AcademicRecord(person_id=person.id, claim_id=claim.id)
    setattr(record, field, value)
    db_session.add(record)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_activities_catalog_and_person_activity_constraints(db_session: Session) -> None:
    activity = Activity(
        name="SYNTHETIC TEST ROBOTICS ACTIVITY",
        category=ActivityCategory.STEM,
        description="SYNTHETIC TEST DESCRIPTION",
        domain="synthetic_test_domain",
    )
    db_session.add(activity)
    db_session.commit()

    duplicate = Activity(
        name="SYNTHETIC TEST ROBOTICS ACTIVITY",
        category=ActivityCategory.STEM,
    )
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    with pytest.raises(DBAPIError):
        db_session.execute(
            text("UPDATE activities SET category = 'Not a category' WHERE id = :id"),
            {"id": activity.id},
        )
    db_session.rollback()

    person = add_person(db_session, "activities")
    claim = add_claim(db_session, person, ClaimType.ACTIVITY)
    db_session.commit()
    participation = PersonActivity(
        person_id=person.id,
        activity_id=activity.id,
        claim_id=claim.id,
        role="SYNTHETIC TEST ROLE",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 12, 31),
        duration_months=12,
        hours_per_week=Decimal("5.00"),
        contribution="SYNTHETIC TEST CONTRIBUTION",
    )
    db_session.add(participation)
    db_session.commit()
    db_session.expire_all()
    stored_participation = db_session.get(PersonActivity, participation.id)
    assert stored_participation is not None
    assert stored_participation.duration_months == 12

    null_duration_claim = add_claim(db_session, person, ClaimType.ACTIVITY)
    null_duration = PersonActivity(
        person_id=person.id,
        activity_id=activity.id,
        claim_id=null_duration_claim.id,
    )
    db_session.add(null_duration)
    db_session.commit()
    db_session.expire_all()
    stored_null_duration = db_session.get(PersonActivity, null_duration.id)
    assert stored_null_duration is not None
    assert stored_null_duration.duration_months is None
    assert stored_null_duration.hours_per_week is None

    db_session.delete(activity)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("duration_months", -1),
        ("hours_per_week", Decimal("168.01")),
    ],
)
def test_person_activity_range_constraints(
    db_session: Session,
    field: str,
    value: object,
) -> None:
    activity = Activity(
        name=f"SYNTHETIC TEST ACTIVITY {field} {value}",
        category=ActivityCategory.OTHER,
    )
    person = add_person(db_session, f"activity-constraint-{field}-{value}")
    claim = add_claim(db_session, person, ClaimType.ACTIVITY)
    db_session.add(activity)
    db_session.commit()
    participation = PersonActivity(
        person_id=person.id,
        activity_id=activity.id,
        claim_id=claim.id,
    )
    setattr(participation, field, value)
    db_session.add(participation)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_person_activity_date_and_unique_claim_constraints(db_session: Session) -> None:
    activity = Activity(
        name="SYNTHETIC TEST ACTIVITY DATE RANGE",
        category=ActivityCategory.OTHER,
    )
    person = add_person(db_session, "activity-dates")
    claim = add_claim(db_session, person, ClaimType.ACTIVITY)
    db_session.add(activity)
    db_session.commit()

    bad_dates = PersonActivity(
        person_id=person.id,
        activity_id=activity.id,
        claim_id=claim.id,
        start_date=date(2025, 1, 1),
        end_date=date(2024, 1, 1),
    )
    db_session.add(bad_dates)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    valid = PersonActivity(
        person_id=person.id,
        activity_id=activity.id,
        claim_id=claim.id,
    )
    db_session.add(valid)
    db_session.commit()

    duplicate_claim = PersonActivity(
        person_id=person.id,
        activity_id=activity.id,
        claim_id=claim.id,
    )
    db_session.add(duplicate_claim)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_achievements_projects_and_research_constraints(db_session: Session) -> None:
    person = add_person(db_session, "records")
    achievement_claim = add_claim(db_session, person, ClaimType.ACHIEVEMENT)
    achievement = Achievement(
        person_id=person.id,
        claim_id=achievement_claim.id,
        title="SYNTHETIC TEST ACHIEVEMENT",
        category="synthetic_test_category",
        competition="SYNTHETIC TEST COMPETITION",
        level="synthetic_test_level",
        award="SYNTHETIC TEST AWARD",
        year=2025,
    )
    project_claim = add_claim(db_session, person, ClaimType.PROJECT)
    project = Project(
        person_id=person.id,
        claim_id=project_claim.id,
        title="SYNTHETIC TEST PROJECT",
        technical_area="SYNTHETIC TEST AREA",
        technologies=["SyntheticLang", "SyntheticDB"],
        public_url="https://example.test/synthetic-project",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 12, 31),
    )
    research_claim = add_claim(db_session, person, ClaimType.RESEARCH_EXPERIENCE)
    research = ResearchExperience(
        person_id=person.id,
        claim_id=research_claim.id,
        field="SYNTHETIC TEST FIELD",
        role="SYNTHETIC TEST ROLE",
        publication="SYNTHETIC TEST PUBLICATION",
        organization="SYNTHETIC TEST ORGANIZATION",
    )
    db_session.add_all([achievement, project, research])
    db_session.commit()
    db_session.expire_all()

    stored_project = db_session.get(Project, project.id)
    assert stored_project is not None
    assert stored_project.technologies == ["SyntheticLang", "SyntheticDB"]
    assert db_session.get(Achievement, achievement.id) is not None
    assert db_session.get(ResearchExperience, research.id) is not None

    bad_achievement = Achievement(
        person_id=person.id,
        claim_id=achievement_claim.id,
        title="SYNTHETIC TEST ACHIEVEMENT",
    )
    db_session.add(bad_achievement)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_project_claim = add_claim(db_session, person, ClaimType.PROJECT)
    bad_project = Project(
        person_id=person.id,
        claim_id=bad_project_claim.id,
        title="SYNTHETIC TEST PROJECT",
        public_url="javascript:alert(1)",
    )
    db_session.add(bad_project)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_research_claim = add_claim(db_session, person, ClaimType.RESEARCH_EXPERIENCE)
    bad_research = ResearchExperience(
        person_id=person.id,
        claim_id=bad_research_claim.id,
        field="   ",
    )
    db_session.add(bad_research)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    blank_achievement_claim = add_claim(db_session, person, ClaimType.ACHIEVEMENT)
    blank_achievement = Achievement(
        person_id=person.id,
        claim_id=blank_achievement_claim.id,
        title="   ",
    )
    db_session.add(blank_achievement)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_year_achievement_claim = add_claim(db_session, person, ClaimType.ACHIEVEMENT)
    bad_year_achievement = Achievement(
        person_id=person.id,
        claim_id=bad_year_achievement_claim.id,
        title="SYNTHETIC TEST ACHIEVEMENT",
        year=1800,
    )
    db_session.add(bad_year_achievement)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_official_cohorts_statistics_and_distributions(db_session: Session) -> None:
    source = add_source(db_session, "official")
    cohort = Cohort(
        source_id=source.id,
        institution="MIT",
        entry_year=2025,
        application_round=None,
        label="SYNTHETIC TEST COHORT",
    )
    db_session.add(cohort)
    db_session.commit()

    duplicate_null_round = Cohort(
        source_id=source.id,
        institution="MIT",
        entry_year=2025,
        application_round=None,
    )
    db_session.add(duplicate_null_round)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    with_round = Cohort(
        source_id=source.id,
        institution="MIT",
        entry_year=2025,
        application_round="SYNTHETIC TEST ROUND",
    )
    db_session.add(with_round)
    db_session.commit()

    statistic = AdmissionStatistic(
        cohort_id=cohort.id,
        source_id=source.id,
        metric_name="SYNTHETIC TEST METRIC",
        value=Decimal("1.0000"),
        unit="SYNTHETIC TEST UNIT",
        population_definition="SYNTHETIC TEST POPULATION DEFINITION",
        methodology_notes="SYNTHETIC TEST METHODOLOGY",
    )
    distribution = AcademicDistribution(
        cohort_id=cohort.id,
        source_id=source.id,
        metric_name="SYNTHETIC TEST DISTRIBUTION METRIC",
        metric_version=None,
        range_label="SYNTHETIC TEST RANGE",
        range_min=Decimal("1"),
        range_max=Decimal("2"),
        count=1,
        percentage=Decimal("50.0000"),
        population_definition="SYNTHETIC TEST POPULATION DEFINITION",
    )
    db_session.add_all([statistic, distribution])
    db_session.commit()
    db_session.expire_all()
    assert db_session.get(AdmissionStatistic, statistic.id) is not None
    assert db_session.get(AcademicDistribution, distribution.id) is not None

    missing_value = AcademicDistribution(
        cohort_id=cohort.id,
        source_id=source.id,
        metric_name="SYNTHETIC TEST DISTRIBUTION METRIC",
        range_label="SYNTHETIC TEST OTHER RANGE",
        population_definition="SYNTHETIC TEST POPULATION DEFINITION",
    )
    db_session.add(missing_value)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_percentage = AcademicDistribution(
        cohort_id=cohort.id,
        source_id=source.id,
        metric_name="SYNTHETIC TEST DISTRIBUTION METRIC",
        range_label="SYNTHETIC TEST THIRD RANGE",
        percentage=Decimal("100.0001"),
        population_definition="SYNTHETIC TEST POPULATION DEFINITION",
    )
    db_session.add(bad_percentage)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    duplicate_distribution = AcademicDistribution(
        cohort_id=cohort.id,
        source_id=source.id,
        metric_name="SYNTHETIC TEST DISTRIBUTION METRIC",
        metric_version=None,
        range_label="SYNTHETIC TEST RANGE",
        count=1,
        population_definition="SYNTHETIC TEST POPULATION DEFINITION",
    )
    db_session.add(duplicate_distribution)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_statistic = AdmissionStatistic(
        cohort_id=cohort.id,
        source_id=source.id,
        metric_name="SYNTHETIC TEST METRIC",
        value=Decimal("1.0000"),
        population_definition="   ",
    )
    db_session.add(bad_statistic)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    statistic_id = statistic.id
    distribution_id = distribution.id
    db_session.delete(cohort)
    db_session.commit()
    assert db_session.get(AdmissionStatistic, statistic_id) is None
    assert db_session.get(AcademicDistribution, distribution_id) is None


def test_provenance_import_review_and_audit_tables(db_session: Session) -> None:
    source = add_source(db_session, "provenance")
    raw_document = RawDocument(
        source_id=source.id,
        url="https://example.test/synthetic-raw-document",
        content_type="text/plain",
        content_hash="b" * 64,
        storage_path="synthetic/internal/raw-document.txt",
        byte_size=10,
        fetched_at=datetime.now(UTC),
    )
    db_session.add(raw_document)
    db_session.flush()
    revision = SourceRevision(
        source_id=source.id,
        raw_document_id=raw_document.id,
        content_hash="b" * 64,
        change_type="synthetic_test_change",
    )
    import_run = ImportRun(
        import_type="synthetic_test_import",
        parameters={"synthetic_test": True},
    )
    db_session.add_all([revision, import_run])
    db_session.flush()
    import_item = ImportItem(
        import_run_id=import_run.id,
        row_number=0,
        item_reference="synthetic-row-0",
        status=ImportItemStatus.PENDING,
        raw_payload={"synthetic_test": True},
        error_message="SYNTHETIC TEST ERROR",
    )
    db_session.add(import_item)
    db_session.flush()

    person = add_person(db_session, "provenance")
    claim = add_claim(db_session, person, ClaimType.PROJECT)
    evidence = add_evidence(db_session, claim, source)
    duplicate = DuplicateCandidate(
        entity_type="person",
        primary_entity_id=person.id,
        candidate_entity_id=add_person(db_session, "provenance-candidate").id,
        score=Decimal("0.5000"),
        reasons=[{"reason": "SYNTHETIC TEST REASON"}],
    )
    db_session.add(duplicate)
    db_session.flush()
    review_item = ReviewQueueItem(
        item_type="claim",
        claim_id=claim.id,
        evidence_id=evidence.id,
        duplicate_candidate_id=duplicate.id,
        priority=2,
    )
    provenance = DataProvenance(
        import_run_id=import_run.id,
        import_item_id=import_item.id,
        raw_document_id=raw_document.id,
        source_id=source.id,
        claim_id=claim.id,
        evidence_id=evidence.id,
        extraction_method="synthetic_test_extraction",
    )
    audit = AuditLog(
        actor="synthetic-test-operator",
        action="synthetic_test_action",
        entity_type="claim",
        entity_id=claim.id,
        before={"state": "before"},
        after={"state": "after"},
    )
    db_session.add_all([review_item, provenance, audit])
    db_session.commit()
    db_session.expire_all()

    stored_run = db_session.get(ImportRun, import_run.id)
    assert stored_run is not None
    assert stored_run.status is ImportRunStatus.PENDING
    stored_review = db_session.get(ReviewQueueItem, review_item.id)
    assert stored_review is not None
    assert stored_review.status is ReviewQueueStatus.PENDING
    assert stored_review.priority == 2
    stored_audit = db_session.get(AuditLog, audit.id)
    assert stored_audit is not None
    assert stored_audit.created_at is not None
    assert stored_audit.after == {"state": "after"}

    db_session.delete(raw_document)
    db_session.commit()
    stored_revision = db_session.get(SourceRevision, revision.id)
    assert stored_revision is not None
    assert stored_revision.raw_document_id is None
    stored_provenance = db_session.get(DataProvenance, provenance.id)
    assert stored_provenance is not None
    assert stored_provenance.raw_document_id is None


def test_service_table_constraints(db_session: Session) -> None:
    source = add_source(db_session, "service-constraints")
    db_session.commit()

    bad_document = RawDocument(
        source_id=source.id,
        url="ftp://example.test/synthetic-raw-document",
        content_hash="b" * 64,
        storage_path="synthetic/internal/raw-document.txt",
        fetched_at=datetime.now(UTC),
    )
    db_session.add(bad_document)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_hash_document = RawDocument(
        source_id=source.id,
        url="https://example.test/synthetic-raw-document",
        content_hash="invalid",
        storage_path="synthetic/internal/raw-document.txt",
        fetched_at=datetime.now(UTC),
    )
    db_session.add(bad_hash_document)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_run = ImportRun(
        import_type="synthetic_test_import",
        status=ImportRunStatus.FAILED,
        started_at=datetime(2025, 1, 2, tzinfo=UTC),
        finished_at=datetime(2025, 1, 1, tzinfo=UTC),
    )
    db_session.add(bad_run)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    run = ImportRun(import_type="synthetic_test_import")
    db_session.add(run)
    db_session.flush()
    bad_item = ImportItem(import_run_id=run.id, row_number=-1)
    db_session.add(bad_item)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_review = ReviewQueueItem(item_type="unknown", priority=1)
    db_session.add(bad_review)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_priority = ReviewQueueItem(item_type="claim", priority=6)
    db_session.add(bad_priority)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    resolved_without_time = ReviewQueueItem(
        item_type="claim",
        status=ReviewQueueStatus.APPROVED,
    )
    db_session.add(resolved_without_time)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    person_a = add_person(db_session, "duplicate-a")
    person_b = add_person(db_session, "duplicate-b")
    db_session.commit()
    self_duplicate = DuplicateCandidate(
        entity_type="person",
        primary_entity_id=person_a.id,
        candidate_entity_id=person_a.id,
    )
    db_session.add(self_duplicate)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_score = DuplicateCandidate(
        entity_type="person",
        primary_entity_id=person_a.id,
        candidate_entity_id=person_b.id,
        score=Decimal("1.5000"),
    )
    db_session.add(bad_score)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    merged_without_decision_time = DuplicateCandidate(
        entity_type="person",
        primary_entity_id=person_a.id,
        candidate_entity_id=person_b.id,
        status="merged",
    )
    db_session.add(merged_without_decision_time)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    blank_actor = AuditLog(
        actor="   ",
        action="synthetic_test_action",
        entity_type="claim",
    )
    db_session.add(blank_actor)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
