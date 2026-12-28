from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.core.config import Settings, get_settings
from app.core.security import AdminIdentity
from app.ingestion.storage import RawSnapshotStorage
from app.schemas.admin import (
    AdminIdentityRead,
    AuditLogListResponse,
    AuditLogRead,
    LoginRequest,
    RawDocumentRead,
    SnapshotCreate,
    SnapshotResponse,
    SourceCreate,
    SourceListResponse,
    SourceRead,
    SourceRevisionListResponse,
    SourceRevisionRead,
    SourceUpdate,
    TokenResponse,
)
from app.services import sources as source_service
from app.services.audit import list_audit_logs
from app.services.auth import AuthenticationError, AuthNotConfiguredError, login_admin

router = APIRouter(prefix="/admin", tags=["admin"])

AdminDep = Annotated[AdminIdentity, Depends(require_admin)]
SessionDep = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _storage(settings: SettingsDep) -> RawSnapshotStorage:
    return RawSnapshotStorage(settings.raw_storage_path)


@router.post("/auth/login", response_model=TokenResponse)
def admin_login(payload: LoginRequest, settings: SettingsDep) -> TokenResponse:
    try:
        session = login_admin(settings, payload.username, payload.password)
    except AuthNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin authentication is not configured",
        ) from exc
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    return TokenResponse(access_token=session.access_token, expires_at=session.expires_at)


@router.get("/auth/me", response_model=AdminIdentityRead)
def admin_me(admin: AdminDep) -> AdminIdentityRead:
    return AdminIdentityRead(subject=admin.subject, role=admin.role)


@router.get("/sources", response_model=SourceListResponse)
def admin_list_sources(
    admin: AdminDep,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SourceListResponse:
    items, total = source_service.list_sources(session, limit=limit, offset=offset)
    return SourceListResponse(
        items=[SourceRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/sources",
    response_model=SourceRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_source(
    payload: SourceCreate,
    admin: AdminDep,
    session: SessionDep,
) -> SourceRead:
    try:
        source = source_service.create_source(session, payload, actor=admin.subject)
    except source_service.SourceConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A source with this URL already exists",
        ) from exc
    return SourceRead.model_validate(source)


@router.get("/sources/{source_id}", response_model=SourceRead)
def admin_get_source(
    source_id: UUID,
    admin: AdminDep,
    session: SessionDep,
) -> SourceRead:
    try:
        source = source_service.get_source(session, source_id)
    except source_service.SourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        ) from exc
    return SourceRead.model_validate(source)


@router.patch("/sources/{source_id}", response_model=SourceRead)
def admin_update_source(
    source_id: UUID,
    payload: SourceUpdate,
    admin: AdminDep,
    session: SessionDep,
) -> SourceRead:
    try:
        source = source_service.update_source(
            session,
            source_id,
            payload,
            actor=admin.subject,
        )
    except source_service.SourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        ) from exc
    except source_service.SourceConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A source with this URL already exists",
        ) from exc
    return SourceRead.model_validate(source)


@router.post(
    "/sources/{source_id}/snapshots",
    response_model=SnapshotResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_record_snapshot(
    source_id: UUID,
    payload: SnapshotCreate,
    admin: AdminDep,
    session: SessionDep,
    storage: Annotated[RawSnapshotStorage, Depends(_storage)],
) -> SnapshotResponse:
    try:
        source, raw_document, revision = source_service.record_snapshot(
            session,
            source_id,
            payload,
            storage=storage,
            actor=admin.subject,
        )
    except source_service.SourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        ) from exc
    except source_service.SourceConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not record source snapshot",
        ) from exc
    return SnapshotResponse(
        source=SourceRead.model_validate(source),
        raw_document=RawDocumentRead.model_validate(raw_document),
        revision=SourceRevisionRead.model_validate(revision),
    )


@router.get(
    "/sources/{source_id}/revisions",
    response_model=SourceRevisionListResponse,
)
def admin_list_source_revisions(
    source_id: UUID,
    admin: AdminDep,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SourceRevisionListResponse:
    try:
        items, total = source_service.list_source_revisions(
            session,
            source_id,
            limit=limit,
            offset=offset,
        )
    except source_service.SourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        ) from exc
    return SourceRevisionListResponse(
        items=[SourceRevisionRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/audit-logs", response_model=AuditLogListResponse)
def admin_list_audit_logs(
    admin: AdminDep,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AuditLogListResponse:
    items, total = list_audit_logs(session, limit=limit, offset=offset)
    return AuditLogListResponse(
        items=[AuditLogRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
