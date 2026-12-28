import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ingestion.storage import RawSnapshotStorage
from app.models import RawDocument, Source, SourceRevision
from app.schemas.admin import SnapshotCreate, SourceCreate, SourceUpdate
from app.services.audit import record_audit, source_snapshot


class SourceNotFoundError(Exception):
    pass


class SourceConflictError(Exception):
    pass


def list_sources(
    session: Session,
    *,
    limit: int,
    offset: int,
) -> tuple[list[Source], int]:
    total = session.scalar(select(func.count()).select_from(Source)) or 0
    items = list(
        session.scalars(
            select(Source)
            .order_by(Source.created_at.desc(), Source.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return items, total


def get_source(session: Session, source_id: uuid.UUID) -> Source:
    source = session.get(Source, source_id)
    if source is None:
        raise SourceNotFoundError("Source not found")
    return source


def create_source(
    session: Session,
    payload: SourceCreate,
    *,
    actor: str,
) -> Source:
    source = Source(**payload.model_dump())
    session.add(source)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise SourceConflictError("A source with this URL already exists") from exc
    record_audit(
        session,
        actor=actor,
        action="source.created",
        entity_type="source",
        entity_id=source.id,
        before=None,
        after=source_snapshot(source),
    )
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise SourceConflictError("A source with this URL already exists") from exc
    session.refresh(source)
    return source


def update_source(
    session: Session,
    source_id: uuid.UUID,
    payload: SourceUpdate,
    *,
    actor: str,
) -> Source:
    source = get_source(session, source_id)
    before = source_snapshot(source)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(source, field, value)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise SourceConflictError("A source with this URL already exists") from exc
    after = source_snapshot(source)
    record_audit(
        session,
        actor=actor,
        action="source.updated",
        entity_type="source",
        entity_id=source.id,
        before=before,
        after=after,
    )
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise SourceConflictError("A source with this URL already exists") from exc
    session.refresh(source)
    return source


def record_snapshot(
    session: Session,
    source_id: uuid.UUID,
    payload: SnapshotCreate,
    *,
    storage: RawSnapshotStorage,
    actor: str,
) -> tuple[Source, RawDocument, SourceRevision]:
    source = get_source(session, source_id)
    before = source_snapshot(source)
    stored = storage.save(
        source.id,
        payload.content.encode("utf-8"),
        payload.content_type,
    )
    fetched_at = payload.fetched_at or datetime.now(UTC)
    raw_document = RawDocument(
        source_id=source.id,
        url=payload.url or source.url,
        content_type=payload.content_type,
        content_hash=stored.content_hash,
        storage_path=stored.storage_path,
        byte_size=stored.byte_size,
        fetched_at=fetched_at,
    )
    session.add(raw_document)
    session.flush()
    change_type = (
        "content_updated"
        if source.content_hash is not None and source.content_hash != stored.content_hash
        else "snapshot_added"
    )
    revision = SourceRevision(
        source_id=source.id,
        raw_document_id=raw_document.id,
        content_hash=stored.content_hash,
        change_type=change_type,
        notes=payload.notes,
    )
    session.add(revision)
    source.content_hash = stored.content_hash
    source.accessed_at = fetched_at
    session.flush()
    record_audit(
        session,
        actor=actor,
        action="source.snapshot_recorded",
        entity_type="source",
        entity_id=source.id,
        before=before,
        after={
            **source_snapshot(source),
            "raw_document_id": raw_document.id,
            "revision_id": revision.id,
            "byte_size": stored.byte_size,
            "content_type": payload.content_type,
        },
    )
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise SourceConflictError("Could not record source snapshot") from exc
    session.refresh(source)
    session.refresh(raw_document)
    session.refresh(revision)
    return source, raw_document, revision


def list_source_revisions(
    session: Session,
    source_id: uuid.UUID,
    *,
    limit: int,
    offset: int,
) -> tuple[list[SourceRevision], int]:
    get_source(session, source_id)
    total = (
        session.scalar(
            select(func.count())
            .select_from(SourceRevision)
            .where(SourceRevision.source_id == source_id)
        )
        or 0
    )
    items = list(
        session.scalars(
            select(SourceRevision)
            .where(SourceRevision.source_id == source_id)
            .order_by(SourceRevision.changed_at.desc(), SourceRevision.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return items, total
