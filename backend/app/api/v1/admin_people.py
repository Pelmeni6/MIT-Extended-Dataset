from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.core.security import AdminIdentity
from app.schemas.people import (
    AcademicRecordCreate,
    AcademicRecordRead,
    AcademicRecordUpdate,
    AchievementCreate,
    AchievementRead,
    AchievementUpdate,
    ActivityCreate,
    ActivityListResponse,
    ActivityRead,
    AdmissionOutcomeCreate,
    AdmissionOutcomeRead,
    AdmissionOutcomeUpdate,
    PersonActivityCreate,
    PersonActivityRead,
    PersonActivityUpdate,
    PersonCreate,
    PersonDetailRead,
    PersonListResponse,
    PersonRead,
    PersonUpdate,
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
    ResearchExperienceCreate,
    ResearchExperienceRead,
    ResearchExperienceUpdate,
)
from app.services import people as people_service
from app.services.sources import SourceNotFoundError

router = APIRouter(prefix="/admin", tags=["admin"])

AdminDep = Annotated[AdminIdentity, Depends(require_admin)]
SessionDep = Annotated[Session, Depends(get_db)]


def _http_error(status_code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail=detail)


def _person_detail_read(detail: people_service.PersonDetail) -> PersonDetailRead:
    base = PersonRead.model_validate(detail.person)
    return PersonDetailRead(
        **base.model_dump(),
        admission_outcomes=[
            AdmissionOutcomeRead.model_validate(item) for item in detail.admission_outcomes
        ],
        academic_records=[
            AcademicRecordRead.model_validate(item) for item in detail.academic_records
        ],
        person_activities=[
            PersonActivityRead.model_validate(item) for item in detail.person_activities
        ],
        achievements=[AchievementRead.model_validate(item) for item in detail.achievements],
        projects=[ProjectRead.model_validate(item) for item in detail.projects],
        research_experiences=[
            ResearchExperienceRead.model_validate(item) for item in detail.research_experiences
        ],
    )


@router.post(
    "/people",
    response_model=PersonRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_person(
    payload: PersonCreate,
    admin: AdminDep,
    session: SessionDep,
) -> PersonRead:
    try:
        person = people_service.create_person(session, payload, actor=admin.subject)
    except people_service.PersonConflictError as exc:
        raise _http_error(status.HTTP_409_CONFLICT, str(exc)) from exc
    return PersonRead.model_validate(person)


@router.get("/people", response_model=PersonListResponse)
def admin_list_people(
    admin: AdminDep,
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PersonListResponse:
    items, total = people_service.list_people(
        session,
        limit=limit,
        offset=offset,
        query=q,
    )
    return PersonListResponse(
        items=[PersonRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/people/{person_id}", response_model=PersonDetailRead)
def admin_get_person(
    person_id: UUID,
    admin: AdminDep,
    session: SessionDep,
) -> PersonDetailRead:
    try:
        detail = people_service.get_person_detail(session, person_id)
    except people_service.PersonNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Person not found") from exc
    return _person_detail_read(detail)


@router.patch("/people/{person_id}", response_model=PersonRead)
def admin_update_person(
    person_id: UUID,
    payload: PersonUpdate,
    admin: AdminDep,
    session: SessionDep,
) -> PersonRead:
    try:
        person = people_service.update_person(
            session,
            person_id,
            payload,
            actor=admin.subject,
        )
    except people_service.PersonNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Person not found") from exc
    except people_service.PersonConflictError as exc:
        raise _http_error(status.HTTP_409_CONFLICT, str(exc)) from exc
    return PersonRead.model_validate(person)


@router.post(
    "/activities",
    response_model=ActivityRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_activity(
    payload: ActivityCreate,
    admin: AdminDep,
    session: SessionDep,
) -> ActivityRead:
    try:
        activity = people_service.create_activity(
            session,
            payload,
            actor=admin.subject,
        )
    except people_service.ActivityConflictError as exc:
        raise _http_error(status.HTTP_409_CONFLICT, str(exc)) from exc
    return ActivityRead.model_validate(activity)


@router.get("/activities", response_model=ActivityListResponse)
def admin_list_activities(
    admin: AdminDep,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ActivityListResponse:
    items, total = people_service.list_activities(
        session,
        limit=limit,
        offset=offset,
    )
    return ActivityListResponse(
        items=[ActivityRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/people/{person_id}/admission-outcomes",
    response_model=AdmissionOutcomeRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_admission_outcome(
    person_id: UUID,
    payload: AdmissionOutcomeCreate,
    admin: AdminDep,
    session: SessionDep,
) -> AdmissionOutcomeRead:
    try:
        record = people_service.create_admission_outcome(
            session,
            person_id,
            payload,
            actor=admin.subject,
        )
    except people_service.PersonNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Person not found") from exc
    except SourceNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Source not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return AdmissionOutcomeRead.model_validate(record)


@router.patch(
    "/admission-outcomes/{record_id}",
    response_model=AdmissionOutcomeRead,
)
def admin_update_admission_outcome(
    record_id: UUID,
    payload: AdmissionOutcomeUpdate,
    admin: AdminDep,
    session: SessionDep,
) -> AdmissionOutcomeRead:
    try:
        record = people_service.update_admission_outcome(
            session,
            record_id,
            payload,
            actor=admin.subject,
        )
    except people_service.RecordNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Record not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return AdmissionOutcomeRead.model_validate(record)


@router.post(
    "/people/{person_id}/academic-records",
    response_model=AcademicRecordRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_academic_record(
    person_id: UUID,
    payload: AcademicRecordCreate,
    admin: AdminDep,
    session: SessionDep,
) -> AcademicRecordRead:
    try:
        record = people_service.create_academic_record(
            session,
            person_id,
            payload,
            actor=admin.subject,
        )
    except people_service.PersonNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Person not found") from exc
    except SourceNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Source not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return AcademicRecordRead.model_validate(record)


@router.patch(
    "/academic-records/{record_id}",
    response_model=AcademicRecordRead,
)
def admin_update_academic_record(
    record_id: UUID,
    payload: AcademicRecordUpdate,
    admin: AdminDep,
    session: SessionDep,
) -> AcademicRecordRead:
    try:
        record = people_service.update_academic_record(
            session,
            record_id,
            payload,
            actor=admin.subject,
        )
    except people_service.RecordNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Record not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return AcademicRecordRead.model_validate(record)


@router.post(
    "/people/{person_id}/person-activities",
    response_model=PersonActivityRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_person_activity(
    person_id: UUID,
    payload: PersonActivityCreate,
    admin: AdminDep,
    session: SessionDep,
) -> PersonActivityRead:
    try:
        record = people_service.create_person_activity(
            session,
            person_id,
            payload,
            actor=admin.subject,
        )
    except people_service.PersonNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Person not found") from exc
    except people_service.ActivityNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Activity not found") from exc
    except SourceNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Source not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return PersonActivityRead.model_validate(record)


@router.patch(
    "/person-activities/{record_id}",
    response_model=PersonActivityRead,
)
def admin_update_person_activity(
    record_id: UUID,
    payload: PersonActivityUpdate,
    admin: AdminDep,
    session: SessionDep,
) -> PersonActivityRead:
    try:
        record = people_service.update_person_activity(
            session,
            record_id,
            payload,
            actor=admin.subject,
        )
    except people_service.RecordNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Record not found") from exc
    except people_service.ActivityNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Activity not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return PersonActivityRead.model_validate(record)


@router.post(
    "/people/{person_id}/achievements",
    response_model=AchievementRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_achievement(
    person_id: UUID,
    payload: AchievementCreate,
    admin: AdminDep,
    session: SessionDep,
) -> AchievementRead:
    try:
        record = people_service.create_achievement(
            session,
            person_id,
            payload,
            actor=admin.subject,
        )
    except people_service.PersonNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Person not found") from exc
    except SourceNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Source not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return AchievementRead.model_validate(record)


@router.patch(
    "/achievements/{record_id}",
    response_model=AchievementRead,
)
def admin_update_achievement(
    record_id: UUID,
    payload: AchievementUpdate,
    admin: AdminDep,
    session: SessionDep,
) -> AchievementRead:
    try:
        record = people_service.update_achievement(
            session,
            record_id,
            payload,
            actor=admin.subject,
        )
    except people_service.RecordNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Record not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return AchievementRead.model_validate(record)


@router.post(
    "/people/{person_id}/projects",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_project(
    person_id: UUID,
    payload: ProjectCreate,
    admin: AdminDep,
    session: SessionDep,
) -> ProjectRead:
    try:
        record = people_service.create_project(
            session,
            person_id,
            payload,
            actor=admin.subject,
        )
    except people_service.PersonNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Person not found") from exc
    except SourceNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Source not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return ProjectRead.model_validate(record)


@router.patch(
    "/projects/{record_id}",
    response_model=ProjectRead,
)
def admin_update_project(
    record_id: UUID,
    payload: ProjectUpdate,
    admin: AdminDep,
    session: SessionDep,
) -> ProjectRead:
    try:
        record = people_service.update_project(
            session,
            record_id,
            payload,
            actor=admin.subject,
        )
    except people_service.RecordNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Record not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return ProjectRead.model_validate(record)


@router.post(
    "/people/{person_id}/research-experiences",
    response_model=ResearchExperienceRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_research_experience(
    person_id: UUID,
    payload: ResearchExperienceCreate,
    admin: AdminDep,
    session: SessionDep,
) -> ResearchExperienceRead:
    try:
        record = people_service.create_research_experience(
            session,
            person_id,
            payload,
            actor=admin.subject,
        )
    except people_service.PersonNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Person not found") from exc
    except SourceNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Source not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return ResearchExperienceRead.model_validate(record)


@router.patch(
    "/research-experiences/{record_id}",
    response_model=ResearchExperienceRead,
)
def admin_update_research_experience(
    record_id: UUID,
    payload: ResearchExperienceUpdate,
    admin: AdminDep,
    session: SessionDep,
) -> ResearchExperienceRead:
    try:
        record = people_service.update_research_experience(
            session,
            record_id,
            payload,
            actor=admin.subject,
        )
    except people_service.RecordNotFoundError as exc:
        raise _http_error(status.HTTP_404_NOT_FOUND, "Record not found") from exc
    except people_service.RecordValidationError as exc:
        raise _http_error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return ResearchExperienceRead.model_validate(record)
