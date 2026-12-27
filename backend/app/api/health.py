import logging
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.core.config import Settings, get_settings
from app.database.health import check_database_connection

DatabaseChecker = Callable[[str], None]
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


def get_database_checker() -> DatabaseChecker:
    return check_database_connection


@router.get("/live")
def health_live() -> dict[str, str]:
    return {"status": "ok"}


@router.get(
    "/ready",
    responses={
        200: {"description": "Service and database are ready"},
        503: {"description": "Database is unavailable"},
    },
)
def health_ready(
    settings: Annotated[Settings, Depends(get_settings)],
    checker: Annotated[DatabaseChecker, Depends(get_database_checker)],
) -> JSONResponse:
    try:
        checker(settings.database_url)
    except Exception as exc:
        logger.error("Database readiness check failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "database": "unavailable"},
        )

    return JSONResponse(
        status_code=200,
        content={"status": "ok", "database": "ok"},
    )
