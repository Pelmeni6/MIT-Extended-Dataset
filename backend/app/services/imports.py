import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, cast

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ingestion.structured import (
    ImportDataError,
    ImportValidationError,
    SourceRow,
    normalize_mapped_values,
    parse_csv_rows,
    parse_json_records,
    request_payload_hash,
    resolve_row_values,
    row_fingerprint,
    validate_mapping,
)
from app.models import (
    AcademicRecord,
    Achievement,
    AdmissionOutcome,
    Claim,
    DataProvenance,
    Evidence,
    ImportItem,
    ImportRun,
    Person,
    PersonActivity,
    Project,
    ResearchExperience,
    Source,
)
from app.models.enums import ImportItemStatus, ImportRunStatus
from app.schemas.imports import (
    CsvImportRequest,
    ExistingPolicy,
    ImportEntityType,
    JsonImportRequest,
)
from app.schemas.people import (
    AcademicRecordCreate,
    AcademicRecordImportRow,
    AchievementCreate,
    AchievementImportRow,
    AdmissionOutcomeCreate,
    AdmissionOutcomeImportRow,
    PersonActivityCreate,
    PersonActivityImportRow,
    PersonCreate,
    PersonUpdate,
    ProjectCreate,
    ProjectImportRow,
    ResearchExperienceCreate,
    ResearchExperienceImportRow,
)
from app.services.audit import record_audit, to_jsonable
from app.services.people import (
    ActivityConflictError,
    ActivityNotFoundError,
    PersonNotFoundError,
    RecordValidationError,
    add_academic_record,
    add_achievement,
    add_admission_outcome,
    add_person,
    add_person_activity,
    add_project,
    add_research_experience,
    resolve_activity_for_import,
    update_person_record,
)
from app.services.sources import SourceNotFoundError
from app.verification.policy import EvidenceClass

StructuredImportRequest = JsonImportRequest | CsvImportRequest
RelatedRecord = (
    AdmissionOutcome | AcademicRecord | PersonActivity | Achievement | Project | ResearchExperience
)

IMPORT_EXTRACTION_METHOD = "structured_import"
IMPORT_IDEMPOTENCY_NAMESPACE = uuid.uuid5(
    uuid.NAMESPACE_URL,
    "mit-extended-dataset/structured-import-idempotency",
)


class ImportMappingError(Exception):
    pass


class ImportConflictError(Exception):
    pass


class ImportRunNotFoundError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class _RowContext:
    entity_type: ImportEntityType
    mapping: dict[str, str]
    run_id: uuid.UUID
    actor: str
    on_existing: ExistingPolicy
    source_id: uuid.UUID | None
    evidence_class: EvidenceClass | None
    statement: str | None
    locator: str | None
    excerpt: str | None


def _run_snapshot(run: ImportRun) -> dict[str, object]:
    return {
        "import_type": run.import_type,
        "status": run.status,
        "triggered_by": run.triggered_by,
        "parameters": run.parameters,
        "summary": run.summary,
        "error_summary": run.error_summary,
    }


def _request_payload_hash(payload: StructuredImportRequest) -> str:
    body = payload.model_dump(mode="json", exclude={"idempotency_key"})
    return request_payload_hash(body)


def _run_parameters(
    payload: StructuredImportRequest,
    payload_sha256: str,
) -> dict[str, object]:
    parameters: dict[str, object] = {
        "entity_type": payload.entity_type,
        "mapping": dict(payload.mapping),
        "on_existing": payload.on_existing,
        "payload_sha256": payload_sha256,
    }
    if payload.source_id is not None:
        parameters["source_id"] = str(payload.source_id)
    if payload.evidence_class is not None:
        parameters["evidence_class"] = payload.evidence_class.value
    if payload.idempotency_key is not None:
        parameters["idempotency_key"] = payload.idempotency_key
    if isinstance(payload, CsvImportRequest):
        parameters["delimiter"] = payload.delimiter
    return parameters


def _existing_run_or_conflict(
    session: Session,
    run_id: uuid.UUID,
    payload_sha256: str,
) -> tuple[ImportRun, bool]:
    existing = session.get(ImportRun, run_id)
    if existing is None:
        raise ImportConflictError("Idempotency key conflict")
    stored_hash = (existing.parameters or {}).get("payload_sha256")
    if stored_hash != payload_sha256:
        raise ImportConflictError("Idempotency key already used with a different payload")
    return existing, True


def _parse_rows(
    payload: StructuredImportRequest,
    mapping: Mapping[str, str],
) -> list[SourceRow]:
    if isinstance(payload, JsonImportRequest):
        return parse_json_records(payload.records)
    return parse_csv_rows(payload.csv_text, payload.delimiter, mapping)


def _finalize_parse_failure(
    session: Session,
    run: ImportRun,
    *,
    actor: str,
    error_summary: str,
) -> ImportRun:
    before = _run_snapshot(run)
    run.status = ImportRunStatus.FAILED
    run.summary = {"total": 0, "imported": 0, "skipped": 0, "failed": 0}
    run.error_summary = error_summary
    run.finished_at = datetime.now(UTC)
    record_audit(
        session,
        actor=actor,
        action="import_run.finished",
        entity_type="import_run",
        entity_id=run.id,
        before=before,
        after=_run_snapshot(run),
    )
    session.commit()
    session.refresh(run)
    return run


def _item_reference(
    values: Mapping[str, Any] | None,
    mapping: Mapping[str, str],
) -> str | None:
    if not values:
        return None
    column = mapping.get("public_identifier")
    if column is None:
        return None
    value = values.get(column)
    if value is None:
        return None
    return str(value).strip()[:500] or None


def _raw_payload(values: Mapping[str, Any] | None) -> dict[str, object] | None:
    if values is None:
        return None
    payload: dict[str, object] = {}
    for key, value in values.items():
        if value is None or isinstance(value, (str, int, float, bool)):
            payload[str(key)] = value
        else:
            payload[str(key)] = to_jsonable(value)
    return payload


def _find_duplicate_item(session: Session, fingerprint: str) -> ImportItem | None:
    statement = (
        select(ImportItem)
        .where(
            ImportItem.status.in_((ImportItemStatus.IMPORTED, ImportItemStatus.SKIPPED)),
            ImportItem.result.contains({"fingerprint": fingerprint}),
        )
        .order_by(ImportItem.created_at.asc(), ImportItem.id.asc())
        .limit(1)
    )
    return session.scalar(statement)


def _handle_duplicate(
    session: Session,
    *,
    item: ImportItem,
    fingerprint: str,
    context: _RowContext,
) -> bool:
    duplicate = _find_duplicate_item(session, fingerprint)
    if duplicate is None:
        return False
    if context.on_existing == "error":
        raise RecordValidationError("Duplicate import row")
    item.status = ImportItemStatus.SKIPPED
    item.result = {
        "fingerprint": fingerprint,
        "reason": "duplicate_row",
        "duplicate_of_item_id": str(duplicate.id),
        "duplicate_of_import_run_id": str(duplicate.import_run_id),
    }
    return True


def _require_person(session: Session, public_identifier: str) -> Person:
    person = session.scalar(select(Person).where(Person.public_identifier == public_identifier))
    if person is None:
        raise RecordValidationError(f"Person not found for public_identifier: {public_identifier}")
    return person


def _finish_related_row(
    session: Session,
    *,
    item: ImportItem,
    context: _RowContext,
    source_id: uuid.UUID,
    fingerprint: str,
    person: Person,
    record: RelatedRecord,
    claim: Claim,
    evidence: Evidence,
) -> None:
    session.add(
        DataProvenance(
            import_run_id=context.run_id,
            import_item_id=item.id,
            source_id=source_id,
            claim_id=claim.id,
            evidence_id=evidence.id,
            extraction_method=IMPORT_EXTRACTION_METHOD,
        )
    )
    item.status = ImportItemStatus.IMPORTED
    item.result = {
        "fingerprint": fingerprint,
        "person_id": str(person.id),
        "record_id": str(record.id),
        "claim_id": str(claim.id),
        "evidence_id": str(evidence.id),
    }


def _process_person_row(
    session: Session,
    *,
    item: ImportItem,
    context: _RowContext,
    normalized: Mapping[str, Any],
) -> None:
    validated = PersonCreate.model_validate(normalized)
    row_payload = validated.model_dump(mode="json")
    item.raw_payload = cast(dict[str, object], row_payload)
    item.item_reference = validated.public_identifier
    fingerprint = row_fingerprint("person", row_payload)
    if _handle_duplicate(
        session,
        item=item,
        fingerprint=fingerprint,
        context=context,
    ):
        return
    existing = session.scalar(
        select(Person)
        .where(Person.public_identifier == validated.public_identifier)
        .with_for_update()
    )
    if existing is not None:
        if context.on_existing == "skip":
            item.status = ImportItemStatus.SKIPPED
            item.result = {
                "fingerprint": fingerprint,
                "reason": "existing_public_identifier",
                "person_id": str(existing.id),
            }
            return
        if context.on_existing == "error":
            raise RecordValidationError("Person with this public_identifier already exists")
        changes = validated.model_dump(exclude_unset=True)
        update_person_record(
            session,
            existing,
            PersonUpdate(**changes),
            actor=context.actor,
        )
        item.status = ImportItemStatus.IMPORTED
        item.result = {
            "fingerprint": fingerprint,
            "person_id": str(existing.id),
            "action": "updated",
        }
        return
    person = add_person(session, validated, actor=context.actor)
    item.status = ImportItemStatus.IMPORTED
    item.result = {
        "fingerprint": fingerprint,
        "person_id": str(person.id),
        "action": "created",
    }


def _process_related_row(
    session: Session,
    *,
    item: ImportItem,
    context: _RowContext,
    normalized: Mapping[str, Any],
) -> None:
    source_id = context.source_id
    evidence_class = context.evidence_class
    if source_id is None or evidence_class is None:
        raise RecordValidationError("source_id and evidence_class are required")

    if context.entity_type == "admission_outcome":
        admission_row = AdmissionOutcomeImportRow.model_validate(normalized)
        row_payload = admission_row.model_dump(mode="json")
        item.raw_payload = cast(dict[str, object], row_payload)
        item.item_reference = admission_row.public_identifier
        fingerprint = row_fingerprint("admission_outcome", row_payload)
        if _handle_duplicate(
            session,
            item=item,
            fingerprint=fingerprint,
            context=context,
        ):
            return
        person = _require_person(session, admission_row.public_identifier)
        admission_payload = AdmissionOutcomeCreate(
            **admission_row.model_dump(exclude={"public_identifier"}),
            source_id=source_id,
            evidence_class=evidence_class,
            statement=context.statement,
            locator=context.locator,
            excerpt=context.excerpt,
        )
        admission_record, claim, evidence = add_admission_outcome(
            session,
            person.id,
            admission_payload,
            actor=context.actor,
        )
        _finish_related_row(
            session,
            item=item,
            context=context,
            source_id=source_id,
            fingerprint=fingerprint,
            person=person,
            record=admission_record,
            claim=claim,
            evidence=evidence,
        )
        return

    if context.entity_type == "academic_record":
        academic_row = AcademicRecordImportRow.model_validate(normalized)
        row_payload = academic_row.model_dump(mode="json")
        item.raw_payload = cast(dict[str, object], row_payload)
        item.item_reference = academic_row.public_identifier
        fingerprint = row_fingerprint("academic_record", row_payload)
        if _handle_duplicate(
            session,
            item=item,
            fingerprint=fingerprint,
            context=context,
        ):
            return
        person = _require_person(session, academic_row.public_identifier)
        academic_payload = AcademicRecordCreate(
            **academic_row.model_dump(exclude={"public_identifier"}),
            source_id=source_id,
            evidence_class=evidence_class,
            statement=context.statement,
            locator=context.locator,
            excerpt=context.excerpt,
        )
        academic_record, claim, evidence = add_academic_record(
            session,
            person.id,
            academic_payload,
            actor=context.actor,
        )
        _finish_related_row(
            session,
            item=item,
            context=context,
            source_id=source_id,
            fingerprint=fingerprint,
            person=person,
            record=academic_record,
            claim=claim,
            evidence=evidence,
        )
        return

    if context.entity_type == "person_activity":
        activity_row = PersonActivityImportRow.model_validate(normalized)
        row_payload = activity_row.model_dump(mode="json")
        item.raw_payload = cast(dict[str, object], row_payload)
        item.item_reference = activity_row.public_identifier
        fingerprint = row_fingerprint("person_activity", row_payload)
        if _handle_duplicate(
            session,
            item=item,
            fingerprint=fingerprint,
            context=context,
        ):
            return
        person = _require_person(session, activity_row.public_identifier)
        activity = resolve_activity_for_import(
            session,
            name=activity_row.activity_name,
            category=activity_row.activity_category,
            actor=context.actor,
        )
        activity_payload = PersonActivityCreate(
            **activity_row.model_dump(
                exclude={
                    "public_identifier",
                    "activity_name",
                    "activity_category",
                }
            ),
            activity_id=activity.id,
            source_id=source_id,
            evidence_class=evidence_class,
            statement=context.statement,
            locator=context.locator,
            excerpt=context.excerpt,
        )
        activity_record, claim, evidence = add_person_activity(
            session,
            person.id,
            activity_payload,
            actor=context.actor,
        )
        _finish_related_row(
            session,
            item=item,
            context=context,
            source_id=source_id,
            fingerprint=fingerprint,
            person=person,
            record=activity_record,
            claim=claim,
            evidence=evidence,
        )
        return

    if context.entity_type == "achievement":
        achievement_row = AchievementImportRow.model_validate(normalized)
        row_payload = achievement_row.model_dump(mode="json")
        item.raw_payload = cast(dict[str, object], row_payload)
        item.item_reference = achievement_row.public_identifier
        fingerprint = row_fingerprint("achievement", row_payload)
        if _handle_duplicate(
            session,
            item=item,
            fingerprint=fingerprint,
            context=context,
        ):
            return
        person = _require_person(session, achievement_row.public_identifier)
        achievement_payload = AchievementCreate(
            **achievement_row.model_dump(exclude={"public_identifier"}),
            source_id=source_id,
            evidence_class=evidence_class,
            statement=context.statement,
            locator=context.locator,
            excerpt=context.excerpt,
        )
        achievement_record, claim, evidence = add_achievement(
            session,
            person.id,
            achievement_payload,
            actor=context.actor,
        )
        _finish_related_row(
            session,
            item=item,
            context=context,
            source_id=source_id,
            fingerprint=fingerprint,
            person=person,
            record=achievement_record,
            claim=claim,
            evidence=evidence,
        )
        return

    if context.entity_type == "project":
        project_row = ProjectImportRow.model_validate(normalized)
        row_payload = project_row.model_dump(mode="json")
        item.raw_payload = cast(dict[str, object], row_payload)
        item.item_reference = project_row.public_identifier
        fingerprint = row_fingerprint("project", row_payload)
        if _handle_duplicate(
            session,
            item=item,
            fingerprint=fingerprint,
            context=context,
        ):
            return
        person = _require_person(session, project_row.public_identifier)
        project_payload = ProjectCreate(
            **project_row.model_dump(exclude={"public_identifier"}),
            source_id=source_id,
            evidence_class=evidence_class,
            statement=context.statement,
            locator=context.locator,
            excerpt=context.excerpt,
        )
        project_record, claim, evidence = add_project(
            session,
            person.id,
            project_payload,
            actor=context.actor,
        )
        _finish_related_row(
            session,
            item=item,
            context=context,
            source_id=source_id,
            fingerprint=fingerprint,
            person=person,
            record=project_record,
            claim=claim,
            evidence=evidence,
        )
        return

    if context.entity_type == "research_experience":
        research_row = ResearchExperienceImportRow.model_validate(normalized)
        row_payload = research_row.model_dump(mode="json")
        item.raw_payload = cast(dict[str, object], row_payload)
        item.item_reference = research_row.public_identifier
        fingerprint = row_fingerprint("research_experience", row_payload)
        if _handle_duplicate(
            session,
            item=item,
            fingerprint=fingerprint,
            context=context,
        ):
            return
        person = _require_person(session, research_row.public_identifier)
        research_payload = ResearchExperienceCreate(
            **research_row.model_dump(exclude={"public_identifier"}),
            source_id=source_id,
            evidence_class=evidence_class,
            statement=context.statement,
            locator=context.locator,
            excerpt=context.excerpt,
        )
        research_record, claim, evidence = add_research_experience(
            session,
            person.id,
            research_payload,
            actor=context.actor,
        )
        _finish_related_row(
            session,
            item=item,
            context=context,
            source_id=source_id,
            fingerprint=fingerprint,
            person=person,
            record=research_record,
            claim=claim,
            evidence=evidence,
        )
        return

    raise RecordValidationError(f"Unsupported import entity_type: {context.entity_type}")


def _process_row(
    session: Session,
    *,
    item: ImportItem,
    context: _RowContext,
    raw_values: Mapping[str, Any],
) -> None:
    resolved = resolve_row_values(raw_values, context.mapping)
    normalized = normalize_mapped_values(resolved)
    if context.entity_type == "person":
        _process_person_row(session, item=item, context=context, normalized=normalized)
        return
    _process_related_row(session, item=item, context=context, normalized=normalized)


def _error_message(exc: Exception) -> str:
    if isinstance(exc, IntegrityError):
        message = "Record violates data constraints"
    elif isinstance(exc, ValidationError):
        parts: list[str] = []
        for error in exc.errors():
            location = ".".join(str(part) for part in error.get("loc", ())) or "row"
            parts.append(f"{location}: {error.get('msg', 'invalid value')}")
        message = "; ".join(parts)
    else:
        message = str(exc) or exc.__class__.__name__
    return message[:2000]


def _process_rows(
    session: Session,
    run: ImportRun,
    payload: StructuredImportRequest,
    mapping: dict[str, str],
    rows: list[SourceRow],
    *,
    actor: str,
) -> tuple[int, int, int]:
    context = _RowContext(
        entity_type=payload.entity_type,
        mapping=mapping,
        run_id=run.id,
        actor=actor,
        on_existing=payload.on_existing,
        source_id=payload.source_id,
        evidence_class=payload.evidence_class,
        statement=payload.statement,
        locator=payload.locator,
        excerpt=payload.excerpt,
    )
    imported = 0
    skipped = 0
    failed = 0
    for row in rows:
        item = ImportItem(
            import_run_id=run.id,
            row_number=row.row_number,
            item_reference=_item_reference(row.values, mapping),
            status=ImportItemStatus.PENDING,
            raw_payload=_raw_payload(row.values),
            result=None,
            error_message=None,
        )
        session.add(item)
        session.flush()
        if row.parse_error is not None or row.values is None:
            item.status = ImportItemStatus.FAILED
            item.error_message = row.parse_error or "Row could not be parsed"
            session.flush()
            failed += 1
            continue
        try:
            with session.begin_nested():
                _process_row(
                    session,
                    item=item,
                    context=context,
                    raw_values=row.values,
                )
                session.flush()
        except (
            ValueError,
            RecordValidationError,
            PersonNotFoundError,
            SourceNotFoundError,
            ActivityNotFoundError,
            ActivityConflictError,
            IntegrityError,
        ) as exc:
            item.status = ImportItemStatus.FAILED
            item.error_message = _error_message(exc)
            session.flush()
            failed += 1
            continue
        if item.status == ImportItemStatus.IMPORTED:
            imported += 1
        elif item.status == ImportItemStatus.SKIPPED:
            skipped += 1
        else:
            item.status = ImportItemStatus.FAILED
            item.error_message = item.error_message or "Row was not processed"
            session.flush()
            failed += 1
    return imported, skipped, failed


def run_structured_import(
    session: Session,
    payload: StructuredImportRequest,
    *,
    import_type: Literal["json", "csv"],
    actor: str,
) -> tuple[ImportRun, bool]:
    try:
        mapping = validate_mapping(payload.entity_type, payload.mapping)
    except ImportValidationError as exc:
        raise ImportMappingError(str(exc)) from exc
    if payload.entity_type != "person" and (
        payload.source_id is None or session.get(Source, payload.source_id) is None
    ):
        raise SourceNotFoundError("Source not found")
    payload_sha256 = _request_payload_hash(payload)
    if payload.idempotency_key is not None:
        run_id = uuid.uuid5(IMPORT_IDEMPOTENCY_NAMESPACE, payload.idempotency_key)
        existing = session.get(ImportRun, run_id)
        if existing is not None:
            return _existing_run_or_conflict(session, run_id, payload_sha256)
    else:
        run_id = uuid.uuid4()
    run = ImportRun(
        id=run_id,
        import_type=import_type,
        status=ImportRunStatus.RUNNING,
        triggered_by=actor,
        parameters=_run_parameters(payload, payload_sha256),
        summary=None,
        error_summary=None,
        started_at=datetime.now(UTC),
        finished_at=None,
    )
    session.add(run)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if payload.idempotency_key is not None:
            return _existing_run_or_conflict(session, run_id, payload_sha256)
        raise ImportConflictError("Import could not be started") from exc
    record_audit(
        session,
        actor=actor,
        action="import_run.started",
        entity_type="import_run",
        entity_id=run.id,
        before=None,
        after=_run_snapshot(run),
    )
    try:
        rows = _parse_rows(payload, mapping)
    except ImportDataError as exc:
        _finalize_parse_failure(session, run, actor=actor, error_summary=str(exc))
        return run, False
    before = _run_snapshot(run)
    imported, skipped, failed = _process_rows(
        session,
        run,
        payload,
        mapping,
        rows,
        actor=actor,
    )
    total = imported + skipped + failed
    if failed == 0:
        final_status = ImportRunStatus.COMPLETED
    elif imported + skipped > 0:
        final_status = ImportRunStatus.PARTIAL
    else:
        final_status = ImportRunStatus.FAILED
    run.status = final_status
    run.summary = {
        "total": total,
        "imported": imported,
        "skipped": skipped,
        "failed": failed,
    }
    run.error_summary = f"{failed} row(s) failed" if failed > 0 else None
    run.finished_at = datetime.now(UTC)
    record_audit(
        session,
        actor=actor,
        action="import_run.finished",
        entity_type="import_run",
        entity_id=run.id,
        before=before,
        after=_run_snapshot(run),
    )
    session.commit()
    session.refresh(run)
    return run, False


def list_import_runs(
    session: Session,
    *,
    limit: int,
    offset: int,
    status: ImportRunStatus | None = None,
    import_type: str | None = None,
) -> tuple[list[ImportRun], int]:
    conditions = []
    if status is not None:
        conditions.append(ImportRun.status == status)
    if import_type:
        conditions.append(ImportRun.import_type == import_type)
    count_statement = select(func.count()).select_from(ImportRun)
    items_statement = select(ImportRun)
    if conditions:
        count_statement = count_statement.where(*conditions)
        items_statement = items_statement.where(*conditions)
    total = session.scalar(count_statement) or 0
    items = list(
        session.scalars(
            items_statement.order_by(ImportRun.created_at.desc(), ImportRun.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return items, total


def get_import_run(session: Session, run_id: uuid.UUID) -> ImportRun:
    run = session.get(ImportRun, run_id)
    if run is None:
        raise ImportRunNotFoundError("Import run not found")
    return run


def list_import_items(
    session: Session,
    run_id: uuid.UUID,
    *,
    limit: int,
    offset: int,
    status: ImportItemStatus | None = None,
) -> tuple[list[ImportItem], int]:
    get_import_run(session, run_id)
    conditions = [ImportItem.import_run_id == run_id]
    if status is not None:
        conditions.append(ImportItem.status == status)
    total = session.scalar(select(func.count()).select_from(ImportItem).where(*conditions)) or 0
    items = list(
        session.scalars(
            select(ImportItem)
            .where(*conditions)
            .order_by(
                ImportItem.row_number.asc(),
                ImportItem.created_at.asc(),
                ImportItem.id.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
    )
    return items, total
