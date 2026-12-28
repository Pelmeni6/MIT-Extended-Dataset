from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.core.security import AdminIdentity
from app.models import ImportRun
from app.models.enums import ImportItemStatus, ImportRunStatus
from app.schemas.imports import (
    CsvImportRequest,
    ImportItemListResponse,
    ImportItemRead,
    ImportRunCreateResponse,
    ImportRunListResponse,
    ImportRunRead,
    JsonImportRequest,
)
from app.services import imports as imports_service
from app.services.sources import SourceNotFoundError

router = APIRouter(prefix="/admin", tags=["admin"])

AdminDep = Annotated[AdminIdentity, Depends(require_admin)]
SessionDep = Annotated[Session, Depends(get_db)]


def _create_response(run: ImportRun, *, replayed: bool) -> ImportRunCreateResponse:
    base = ImportRunRead.model_validate(run)
    return ImportRunCreateResponse(**base.model_dump(), replayed=replayed)


def _execute_import(
    session: Session,
    payload: JsonImportRequest | CsvImportRequest,
    *,
    import_type: str,
    actor: str,
) -> tuple[ImportRun, bool]:
    try:
        if import_type == "json":
            if not isinstance(payload, JsonImportRequest):
                raise imports_service.ImportMappingError("JSON payload is required")
            return imports_service.run_structured_import(
                session,
                payload,
                import_type="json",
                actor=actor,
            )
        if not isinstance(payload, CsvImportRequest):
            raise imports_service.ImportMappingError("CSV payload is required")
        return imports_service.run_structured_import(
            session,
            payload,
            import_type="csv",
            actor=actor,
        )
    except imports_service.ImportMappingError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except SourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        ) from exc
    except imports_service.ImportConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/imports/json",
    response_model=ImportRunCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_import_json(
    payload: JsonImportRequest,
    response: Response,
    admin: AdminDep,
    session: SessionDep,
) -> ImportRunCreateResponse:
    run, replayed = _execute_import(
        session,
        payload,
        import_type="json",
        actor=admin.subject,
    )
    if replayed:
        response.status_code = status.HTTP_200_OK
    return _create_response(run, replayed=replayed)


@router.post(
    "/imports/csv",
    response_model=ImportRunCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_import_csv(
    payload: CsvImportRequest,
    response: Response,
    admin: AdminDep,
    session: SessionDep,
) -> ImportRunCreateResponse:
    run, replayed = _execute_import(
        session,
        payload,
        import_type="csv",
        actor=admin.subject,
    )
    if replayed:
        response.status_code = status.HTTP_200_OK
    return _create_response(run, replayed=replayed)


@router.get("/imports", response_model=ImportRunListResponse)
def admin_list_imports(
    admin: AdminDep,
    session: SessionDep,
    status_filter: Annotated[ImportRunStatus | None, Query(alias="status")] = None,
    import_type: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ImportRunListResponse:
    items, total = imports_service.list_import_runs(
        session,
        limit=limit,
        offset=offset,
        status=status_filter,
        import_type=import_type,
    )
    return ImportRunListResponse(
        items=[ImportRunRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/imports/{run_id}", response_model=ImportRunRead)
def admin_get_import(
    run_id: UUID,
    admin: AdminDep,
    session: SessionDep,
) -> ImportRunRead:
    try:
        run = imports_service.get_import_run(session, run_id)
    except imports_service.ImportRunNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Import run not found",
        ) from exc
    return ImportRunRead.model_validate(run)


@router.get("/imports/{run_id}/items", response_model=ImportItemListResponse)
def admin_list_import_items(
    run_id: UUID,
    admin: AdminDep,
    session: SessionDep,
    status_filter: Annotated[ImportItemStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ImportItemListResponse:
    try:
        items, total = imports_service.list_import_items(
            session,
            run_id,
            limit=limit,
            offset=offset,
            status=status_filter,
        )
    except imports_service.ImportRunNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Import run not found",
        ) from exc
    return ImportItemListResponse(
        items=[ImportItemRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
