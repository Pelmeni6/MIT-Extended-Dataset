from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.admin_imports import router as admin_imports_router
from app.api.v1.admin_people import router as admin_people_router
from app.api.v1.admin_verification import router as admin_verification_router

router = APIRouter()
router.include_router(admin_router)
router.include_router(admin_verification_router)
router.include_router(admin_people_router)
router.include_router(admin_imports_router)
