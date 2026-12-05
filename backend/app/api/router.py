from fastapi import APIRouter

from app.api.routes import admin, auth, chat, entities, health, media, search

router = APIRouter(prefix="/api")
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(admin.router)
router.include_router(admin.actions_router)
router.include_router(entities.router)
router.include_router(search.router)
router.include_router(chat.router)
router.include_router(media.router)
