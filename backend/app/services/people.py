import uuid
from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AcademicRecord,
    Achievement,
    Activity,
    AdmissionOutcome,
    Claim,
    DataProvenance,
    Evidence,
    Person,
    PersonActivity,
    Project,
    ResearchExperience,
    Source,
)
from app.models.enums import (
    ActivityCategory,
    ClaimType,
    EvidenceStatus,
    VerificationStatus,
)
from app.schemas.people import (
    ACADEMIC_METRIC_FIELDS,
    AcademicRecordCreate,
    AcademicRecordUpdate,
    AchievementCreate,
    AchievementUpdate,
    ActivityCreate,
    AdmissionOutcomeCreate,
    AdmissionOutcomeUpdate,
    PersonActivityCreate,
    PersonActivityUpdate,
    PersonCreate,
    PersonUpdate,
    ProjectCreate,
    ProjectUpdate,
    ResearchExperienceCreate,
    ResearchExperienceUpdate,
)
from app.services.audit import record_audit
from app.services.sources import SourceNotFoundError
from app.services.verification import claim_snapshot, evidence_snapshot
from app.verification.policy import EvidenceClass


class PersonNotFoundError(Exception):
    pass


class PersonConflictError(Exception):
    pass


class ActivityNotFoundError(Exception):
    pass


class ActivityConflictError(Exception):
    pass


class RecordNotFoundError(Exception):
    pass


class RecordValidationError(Exception):
    pass


@dataclass(slots=True)
class PersonDetail:
    person: Person
    admission_outcomes: list[AdmissionOutcome]
    academic_records: list[AcademicRecord]
    person_activities: list[PersonActivity]
    achievements: list[Achievement]
    projects: list[Project]
    research_experiences: list[ResearchExperience]


def person_snapshot(person: Person) -> dict[str, object]:
    return {
        "public_identifier": person.public_identifier,
        "display_name": person.display_name,
        "normalized_name": person.normalized_name,
        "public_bio": person.public_bio,
        "country": person.country,
        "region": person.region,
        "school_type": person.school_type,
    }


def activity_snapshot(activity: Activity) -> dict[str, object]:
    return {
        "name": activity.name,
        "category": activity.category,
        "description": activity.description,
        "domain": activity.domain,
    }


def admission_outcome_snapshot(record: AdmissionOutcome) -> dict[str, object]:
    return {
        "person_id": record.person_id,
        "claim_id": record.claim_id,
        "institution": record.institution,
        "entry_year": record.entry_year,
        "application_round": record.application_round,
        "admission_status": record.admission_status,
    }


def academic_record_snapshot(record: AcademicRecord) -> dict[str, object]:
    return {
        "person_id": record.person_id,
        "claim_id": record.claim_id,
        "record_year": record.record_year,
        "gpa": record.gpa,
        "gpa_scale": record.gpa_scale,
        "sat_math": record.sat_math,
        "sat_ebrw": record.sat_ebrw,
        "sat_version": record.sat_version,
        "act_composite": record.act_composite,
        "ap_results": record.ap_results,
        "ib_results": record.ib_results,
        "context": record.context,
    }


def person_activity_snapshot(record: PersonActivity) -> dict[str, object]:
    return {
        "person_id": record.person_id,
        "activity_id": record.activity_id,
        "claim_id": record.claim_id,
        "role": record.role,
        "start_date": record.start_date,
        "end_date": record.end_date,
        "duration_months": record.duration_months,
        "hours_per_week": record.hours_per_week,
        "contribution": record.contribution,
        "leadership_level": record.leadership_level,
    }


def achievement_snapshot(record: Achievement) -> dict[str, object]:
    return {
        "person_id": record.person_id,
        "claim_id": record.claim_id,
        "title": record.title,
        "category": record.category,
        "competition": record.competition,
        "level": record.level,
        "award": record.award,
        "year": record.year,
        "description": record.description,
    }


def project_snapshot(record: Project) -> dict[str, object]:
    return {
        "person_id": record.person_id,
        "claim_id": record.claim_id,
        "title": record.title,
        "description": record.description,
        "technical_area": record.technical_area,
        "technologies": record.technologies,
        "public_url": record.public_url,
        "impact": record.impact,
        "start_date": record.start_date,
        "end_date": record.end_date,
    }


def research_experience_snapshot(record: ResearchExperience) -> dict[str, object]:
    return {
        "person_id": record.person_id,
        "claim_id": record.claim_id,
        "field": record.field,
        "role": record.role,
        "publication": record.publication,
        "organization": record.organization,
        "description": record.description,
        "start_date": record.start_date,
        "end_date": record.end_date,
    }


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def get_person(session: Session, person_id: uuid.UUID) -> Person:
    person = session.get(Person, person_id)
    if person is None:
        raise PersonNotFoundError("Person not found")
    return person


def list_people(
    session: Session,
    *,
    limit: int,
    offset: int,
    query: str | None = None,
) -> tuple[list[Person], int]:
    count_statement = select(func.count()).select_from(Person)
    items_statement = select(Person)
    if query is not None and query.strip():
        pattern = f"%{_escape_like(query.strip())}%"
        condition = or_(
            Person.public_identifier.ilike(pattern, escape="\\"),
            Person.display_name.ilike(pattern, escape="\\"),
        )
        count_statement = count_statement.where(condition)
        items_statement = items_statement.where(condition)
    total = session.scalar(count_statement) or 0
    items = list(
        session.scalars(
            items_statement.order_by(Person.created_at.desc(), Person.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return items, total


def add_person(session: Session, payload: PersonCreate, *, actor: str) -> Person:
    person = Person(**payload.model_dump())
    session.add(person)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="person.created",
        entity_type="person",
        entity_id=person.id,
        before=None,
        after=person_snapshot(person),
    )
    return person


def create_person(session: Session, payload: PersonCreate, *, actor: str) -> Person:
    try:
        person = add_person(session, payload, actor=actor)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise PersonConflictError("A person with this public identifier already exists") from exc
    session.refresh(person)
    return person


def update_person_record(
    session: Session,
    person: Person,
    payload: PersonUpdate,
    *,
    actor: str,
) -> Person:
    before = person_snapshot(person)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(person, field, value)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="person.updated",
        entity_type="person",
        entity_id=person.id,
        before=before,
        after=person_snapshot(person),
    )
    return person


def update_person(
    session: Session,
    person_id: uuid.UUID,
    payload: PersonUpdate,
    *,
    actor: str,
) -> Person:
    person = get_person(session, person_id)
    try:
        update_person_record(session, person, payload, actor=actor)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise PersonConflictError("A person with this public identifier already exists") from exc
    session.refresh(person)
    return person


def get_person_detail(session: Session, person_id: uuid.UUID) -> PersonDetail:
    person = get_person(session, person_id)
    admission_outcomes = list(
        session.scalars(
            select(AdmissionOutcome)
            .where(AdmissionOutcome.person_id == person.id)
            .order_by(AdmissionOutcome.created_at.asc(), AdmissionOutcome.id.asc())
        )
    )
    academic_records = list(
        session.scalars(
            select(AcademicRecord)
            .where(AcademicRecord.person_id == person.id)
            .order_by(AcademicRecord.created_at.asc(), AcademicRecord.id.asc())
        )
    )
    person_activities = list(
        session.scalars(
            select(PersonActivity)
            .where(PersonActivity.person_id == person.id)
            .order_by(PersonActivity.created_at.asc(), PersonActivity.id.asc())
        )
    )
    achievements = list(
        session.scalars(
            select(Achievement)
            .where(Achievement.person_id == person.id)
            .order_by(Achievement.created_at.asc(), Achievement.id.asc())
        )
    )
    projects = list(
        session.scalars(
            select(Project)
            .where(Project.person_id == person.id)
            .order_by(Project.created_at.asc(), Project.id.asc())
        )
    )
    research_experiences = list(
        session.scalars(
            select(ResearchExperience)
            .where(ResearchExperience.person_id == person.id)
            .order_by(ResearchExperience.created_at.asc(), ResearchExperience.id.asc())
        )
    )
    return PersonDetail(
        person=person,
        admission_outcomes=admission_outcomes,
        academic_records=academic_records,
        person_activities=person_activities,
        achievements=achievements,
        projects=projects,
        research_experiences=research_experiences,
    )


def create_activity(session: Session, payload: ActivityCreate, *, actor: str) -> Activity:
    activity = Activity(
        name=payload.name,
        category=payload.category,
        description=payload.description,
        domain=payload.domain,
    )
    session.add(activity)
    try:
        session.flush()
        record_audit(
            session,
            actor=actor,
            action="activity.created",
            entity_type="activity",
            entity_id=activity.id,
            before=None,
            after=activity_snapshot(activity),
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ActivityConflictError("An activity with this name already exists") from exc
    session.refresh(activity)
    return activity


def list_activities(
    session: Session,
    *,
    limit: int,
    offset: int,
) -> tuple[list[Activity], int]:
    total = session.scalar(select(func.count()).select_from(Activity)) or 0
    items = list(
        session.scalars(
            select(Activity)
            .order_by(Activity.name.asc(), Activity.id.asc())
            .limit(limit)
            .offset(offset)
        )
    )
    return items, total


def get_activity(session: Session, activity_id: uuid.UUID) -> Activity:
    activity = session.get(Activity, activity_id)
    if activity is None:
        raise ActivityNotFoundError("Activity not found")
    return activity


def resolve_activity_for_import(
    session: Session,
    *,
    name: str,
    category: ActivityCategory,
    actor: str,
) -> Activity:
    existing = session.scalar(select(Activity).where(Activity.name == name))
    if existing is not None:
        if existing.category != category:
            raise RecordValidationError(
                "Activity category does not match the existing catalog entry"
            )
        return existing
    activity = Activity(name=name, category=category)
    session.add(activity)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="activity.created",
        entity_type="activity",
        entity_id=activity.id,
        before=None,
        after=activity_snapshot(activity),
    )
    return activity


def _create_claim_evidence(
    session: Session,
    *,
    person: Person,
    source_id: uuid.UUID,
    claim_type: ClaimType,
    evidence_class: EvidenceClass,
    statement: str | None,
    locator: str | None,
    excerpt: str | None,
    actor: str,
) -> tuple[Claim, Evidence]:
    source = session.get(Source, source_id)
    if source is None:
        raise SourceNotFoundError("Source not found")
    claim = Claim(
        person_id=person.id,
        claim_type=claim_type,
        statement=statement,
        verification_status=VerificationStatus.UNCONFIRMED,
    )
    session.add(claim)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="claim.created",
        entity_type="claim",
        entity_id=claim.id,
        before=None,
        after=claim_snapshot(claim),
    )
    evidence = Evidence(
        claim_id=claim.id,
        source_id=source.id,
        evidence_class=evidence_class.value,
        locator=locator,
        excerpt=excerpt,
        status=EvidenceStatus.PENDING,
        verified_at=None,
    )
    session.add(evidence)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="evidence.created",
        entity_type="evidence",
        entity_id=evidence.id,
        before=None,
        after=evidence_snapshot(evidence),
    )
    return claim, evidence


def add_admission_outcome(
    session: Session,
    person_id: uuid.UUID,
    payload: AdmissionOutcomeCreate,
    *,
    actor: str,
) -> tuple[AdmissionOutcome, Claim, Evidence]:
    person = get_person(session, person_id)
    claim, evidence = _create_claim_evidence(
        session,
        person=person,
        source_id=payload.source_id,
        claim_type=ClaimType.ADMISSION_OUTCOME,
        evidence_class=payload.evidence_class,
        statement=payload.statement,
        locator=payload.locator,
        excerpt=payload.excerpt,
        actor=actor,
    )
    record = AdmissionOutcome(
        person_id=person.id,
        claim_id=claim.id,
        institution=payload.institution,
        entry_year=payload.entry_year,
        application_round=payload.application_round,
        admission_status=payload.admission_status,
    )
    session.add(record)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="admission_outcome.created",
        entity_type="admission_outcome",
        entity_id=record.id,
        before=None,
        after=admission_outcome_snapshot(record),
    )
    return record, claim, evidence


def create_admission_outcome(
    session: Session,
    person_id: uuid.UUID,
    payload: AdmissionOutcomeCreate,
    *,
    actor: str,
) -> AdmissionOutcome:
    try:
        record, claim, evidence = add_admission_outcome(
            session,
            person_id,
            payload,
            actor=actor,
        )
        session.add(
            DataProvenance(
                source_id=payload.source_id,
                claim_id=claim.id,
                evidence_id=evidence.id,
                extraction_method="manual_entry",
            )
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    except Exception:
        session.rollback()
        raise
    session.refresh(record)
    return record


def update_admission_outcome(
    session: Session,
    record_id: uuid.UUID,
    payload: AdmissionOutcomeUpdate,
    *,
    actor: str,
) -> AdmissionOutcome:
    record = session.get(AdmissionOutcome, record_id)
    if record is None:
        raise RecordNotFoundError("Record not found")
    before = admission_outcome_snapshot(record)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(record, field, value)
    try:
        session.flush()
        record_audit(
            session,
            actor=actor,
            action="admission_outcome.updated",
            entity_type="admission_outcome",
            entity_id=record.id,
            before=before,
            after=admission_outcome_snapshot(record),
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    session.refresh(record)
    return record


def add_academic_record(
    session: Session,
    person_id: uuid.UUID,
    payload: AcademicRecordCreate,
    *,
    actor: str,
) -> tuple[AcademicRecord, Claim, Evidence]:
    person = get_person(session, person_id)
    claim, evidence = _create_claim_evidence(
        session,
        person=person,
        source_id=payload.source_id,
        claim_type=ClaimType.ACADEMIC_RECORD,
        evidence_class=payload.evidence_class,
        statement=payload.statement,
        locator=payload.locator,
        excerpt=payload.excerpt,
        actor=actor,
    )
    record = AcademicRecord(
        person_id=person.id,
        claim_id=claim.id,
        record_year=payload.record_year,
        gpa=payload.gpa,
        gpa_scale=payload.gpa_scale,
        sat_math=payload.sat_math,
        sat_ebrw=payload.sat_ebrw,
        sat_version=payload.sat_version,
        act_composite=payload.act_composite,
        ap_results=payload.ap_results,
        ib_results=payload.ib_results,
        context=payload.context,
    )
    session.add(record)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="academic_record.created",
        entity_type="academic_record",
        entity_id=record.id,
        before=None,
        after=academic_record_snapshot(record),
    )
    return record, claim, evidence


def create_academic_record(
    session: Session,
    person_id: uuid.UUID,
    payload: AcademicRecordCreate,
    *,
    actor: str,
) -> AcademicRecord:
    try:
        record, claim, evidence = add_academic_record(
            session,
            person_id,
            payload,
            actor=actor,
        )
        session.add(
            DataProvenance(
                source_id=payload.source_id,
                claim_id=claim.id,
                evidence_id=evidence.id,
                extraction_method="manual_entry",
            )
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    except Exception:
        session.rollback()
        raise
    session.refresh(record)
    return record


def update_academic_record(
    session: Session,
    record_id: uuid.UUID,
    payload: AcademicRecordUpdate,
    *,
    actor: str,
) -> AcademicRecord:
    record = session.get(AcademicRecord, record_id)
    if record is None:
        raise RecordNotFoundError("Record not found")
    before = academic_record_snapshot(record)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(record, field, value)
    if not any(getattr(record, field) is not None for field in ACADEMIC_METRIC_FIELDS):
        session.rollback()
        raise RecordValidationError("At least one academic field must be provided")
    try:
        session.flush()
        record_audit(
            session,
            actor=actor,
            action="academic_record.updated",
            entity_type="academic_record",
            entity_id=record.id,
            before=before,
            after=academic_record_snapshot(record),
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    session.refresh(record)
    return record


def add_person_activity(
    session: Session,
    person_id: uuid.UUID,
    payload: PersonActivityCreate,
    *,
    actor: str,
) -> tuple[PersonActivity, Claim, Evidence]:
    person = get_person(session, person_id)
    activity = get_activity(session, payload.activity_id)
    claim, evidence = _create_claim_evidence(
        session,
        person=person,
        source_id=payload.source_id,
        claim_type=ClaimType.ACTIVITY,
        evidence_class=payload.evidence_class,
        statement=payload.statement,
        locator=payload.locator,
        excerpt=payload.excerpt,
        actor=actor,
    )
    record = PersonActivity(
        person_id=person.id,
        activity_id=activity.id,
        claim_id=claim.id,
        role=payload.role,
        start_date=payload.start_date,
        end_date=payload.end_date,
        duration_months=payload.duration_months,
        hours_per_week=payload.hours_per_week,
        contribution=payload.contribution,
        leadership_level=payload.leadership_level,
    )
    session.add(record)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="person_activity.created",
        entity_type="person_activity",
        entity_id=record.id,
        before=None,
        after=person_activity_snapshot(record),
    )
    return record, claim, evidence


def create_person_activity(
    session: Session,
    person_id: uuid.UUID,
    payload: PersonActivityCreate,
    *,
    actor: str,
) -> PersonActivity:
    try:
        record, claim, evidence = add_person_activity(
            session,
            person_id,
            payload,
            actor=actor,
        )
        session.add(
            DataProvenance(
                source_id=payload.source_id,
                claim_id=claim.id,
                evidence_id=evidence.id,
                extraction_method="manual_entry",
            )
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    except Exception:
        session.rollback()
        raise
    session.refresh(record)
    return record


def update_person_activity(
    session: Session,
    record_id: uuid.UUID,
    payload: PersonActivityUpdate,
    *,
    actor: str,
) -> PersonActivity:
    record = session.get(PersonActivity, record_id)
    if record is None:
        raise RecordNotFoundError("Record not found")
    before = person_activity_snapshot(record)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(record, field, value)
    if (
        record.start_date is not None
        and record.end_date is not None
        and record.end_date < record.start_date
    ):
        session.rollback()
        raise RecordValidationError("end_date must not be earlier than start_date")
    try:
        if "activity_id" in changes:
            get_activity(session, record.activity_id)
        session.flush()
        record_audit(
            session,
            actor=actor,
            action="person_activity.updated",
            entity_type="person_activity",
            entity_id=record.id,
            before=before,
            after=person_activity_snapshot(record),
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    except ActivityNotFoundError:
        session.rollback()
        raise
    session.refresh(record)
    return record


def add_achievement(
    session: Session,
    person_id: uuid.UUID,
    payload: AchievementCreate,
    *,
    actor: str,
) -> tuple[Achievement, Claim, Evidence]:
    person = get_person(session, person_id)
    claim, evidence = _create_claim_evidence(
        session,
        person=person,
        source_id=payload.source_id,
        claim_type=ClaimType.ACHIEVEMENT,
        evidence_class=payload.evidence_class,
        statement=payload.statement,
        locator=payload.locator,
        excerpt=payload.excerpt,
        actor=actor,
    )
    record = Achievement(
        person_id=person.id,
        claim_id=claim.id,
        title=payload.title,
        category=payload.category,
        competition=payload.competition,
        level=payload.level,
        award=payload.award,
        year=payload.year,
        description=payload.description,
    )
    session.add(record)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="achievement.created",
        entity_type="achievement",
        entity_id=record.id,
        before=None,
        after=achievement_snapshot(record),
    )
    return record, claim, evidence


def create_achievement(
    session: Session,
    person_id: uuid.UUID,
    payload: AchievementCreate,
    *,
    actor: str,
) -> Achievement:
    try:
        record, claim, evidence = add_achievement(
            session,
            person_id,
            payload,
            actor=actor,
        )
        session.add(
            DataProvenance(
                source_id=payload.source_id,
                claim_id=claim.id,
                evidence_id=evidence.id,
                extraction_method="manual_entry",
            )
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    except Exception:
        session.rollback()
        raise
    session.refresh(record)
    return record


def update_achievement(
    session: Session,
    record_id: uuid.UUID,
    payload: AchievementUpdate,
    *,
    actor: str,
) -> Achievement:
    record = session.get(Achievement, record_id)
    if record is None:
        raise RecordNotFoundError("Record not found")
    before = achievement_snapshot(record)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(record, field, value)
    try:
        session.flush()
        record_audit(
            session,
            actor=actor,
            action="achievement.updated",
            entity_type="achievement",
            entity_id=record.id,
            before=before,
            after=achievement_snapshot(record),
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    session.refresh(record)
    return record


def add_project(
    session: Session,
    person_id: uuid.UUID,
    payload: ProjectCreate,
    *,
    actor: str,
) -> tuple[Project, Claim, Evidence]:
    person = get_person(session, person_id)
    claim, evidence = _create_claim_evidence(
        session,
        person=person,
        source_id=payload.source_id,
        claim_type=ClaimType.PROJECT,
        evidence_class=payload.evidence_class,
        statement=payload.statement,
        locator=payload.locator,
        excerpt=payload.excerpt,
        actor=actor,
    )
    record = Project(
        person_id=person.id,
        claim_id=claim.id,
        title=payload.title,
        description=payload.description,
        technical_area=payload.technical_area,
        technologies=payload.technologies,
        public_url=payload.public_url,
        impact=payload.impact,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    session.add(record)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="project.created",
        entity_type="project",
        entity_id=record.id,
        before=None,
        after=project_snapshot(record),
    )
    return record, claim, evidence


def create_project(
    session: Session,
    person_id: uuid.UUID,
    payload: ProjectCreate,
    *,
    actor: str,
) -> Project:
    try:
        record, claim, evidence = add_project(
            session,
            person_id,
            payload,
            actor=actor,
        )
        session.add(
            DataProvenance(
                source_id=payload.source_id,
                claim_id=claim.id,
                evidence_id=evidence.id,
                extraction_method="manual_entry",
            )
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    except Exception:
        session.rollback()
        raise
    session.refresh(record)
    return record


def update_project(
    session: Session,
    record_id: uuid.UUID,
    payload: ProjectUpdate,
    *,
    actor: str,
) -> Project:
    record = session.get(Project, record_id)
    if record is None:
        raise RecordNotFoundError("Record not found")
    before = project_snapshot(record)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(record, field, value)
    if (
        record.start_date is not None
        and record.end_date is not None
        and record.end_date < record.start_date
    ):
        session.rollback()
        raise RecordValidationError("end_date must not be earlier than start_date")
    try:
        session.flush()
        record_audit(
            session,
            actor=actor,
            action="project.updated",
            entity_type="project",
            entity_id=record.id,
            before=before,
            after=project_snapshot(record),
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    session.refresh(record)
    return record


def add_research_experience(
    session: Session,
    person_id: uuid.UUID,
    payload: ResearchExperienceCreate,
    *,
    actor: str,
) -> tuple[ResearchExperience, Claim, Evidence]:
    person = get_person(session, person_id)
    claim, evidence = _create_claim_evidence(
        session,
        person=person,
        source_id=payload.source_id,
        claim_type=ClaimType.RESEARCH_EXPERIENCE,
        evidence_class=payload.evidence_class,
        statement=payload.statement,
        locator=payload.locator,
        excerpt=payload.excerpt,
        actor=actor,
    )
    record = ResearchExperience(
        person_id=person.id,
        claim_id=claim.id,
        field=payload.field,
        role=payload.role,
        publication=payload.publication,
        organization=payload.organization,
        description=payload.description,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    session.add(record)
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="research_experience.created",
        entity_type="research_experience",
        entity_id=record.id,
        before=None,
        after=research_experience_snapshot(record),
    )
    return record, claim, evidence


def create_research_experience(
    session: Session,
    person_id: uuid.UUID,
    payload: ResearchExperienceCreate,
    *,
    actor: str,
) -> ResearchExperience:
    try:
        record, claim, evidence = add_research_experience(
            session,
            person_id,
            payload,
            actor=actor,
        )
        session.add(
            DataProvenance(
                source_id=payload.source_id,
                claim_id=claim.id,
                evidence_id=evidence.id,
                extraction_method="manual_entry",
            )
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    except Exception:
        session.rollback()
        raise
    session.refresh(record)
    return record


def update_research_experience(
    session: Session,
    record_id: uuid.UUID,
    payload: ResearchExperienceUpdate,
    *,
    actor: str,
) -> ResearchExperience:
    record = session.get(ResearchExperience, record_id)
    if record is None:
        raise RecordNotFoundError("Record not found")
    before = research_experience_snapshot(record)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(record, field, value)
    if (
        record.start_date is not None
        and record.end_date is not None
        and record.end_date < record.start_date
    ):
        session.rollback()
        raise RecordValidationError("end_date must not be earlier than start_date")
    try:
        session.flush()
        record_audit(
            session,
            actor=actor,
            action="research_experience.updated",
            entity_type="research_experience",
            entity_id=record.id,
            before=before,
            after=research_experience_snapshot(record),
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise RecordValidationError("Record violates data constraints") from exc
    session.refresh(record)
    return record
