from fastapi import APIRouter

from app.api.routes import entities, health

router = APIRouter(prefix="/api")
router.include_router(health.router)
router.include_router(entities.router)
