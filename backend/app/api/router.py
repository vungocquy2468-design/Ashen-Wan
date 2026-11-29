from fastapi import APIRouter

from app.api.routes import chat, entities, health, search

router = APIRouter(prefix="/api")
router.include_router(health.router)
router.include_router(entities.router)
router.include_router(search.router)
router.include_router(chat.router)
