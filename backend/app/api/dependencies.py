from secrets import compare_digest

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.services import auth_service
from app.storage.postgres.connection import get_engine

engine = get_engine()
AUTH_HEADERS = {"Cache-Control": "no-store", "Pragma": "no-cache", "Referrer-Policy": "no-referrer"}


def get_auth_engine() -> Engine:
    return engine


def get_optional_user(request: Request, response: Response, db: Engine = Depends(get_auth_engine)) -> dict | None:
    response.headers.update(AUTH_HEADERS)
    try:
        return auth_service.current_user(db, request.cookies.get(settings.auth_session_cookie))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Login temporarily unavailable", headers=AUTH_HEADERS) from None


def get_current_user(user: dict | None = Depends(get_optional_user)) -> dict:
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated", headers=AUTH_HEADERS)
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required", headers=AUTH_HEADERS)
    return user


def require_chat_user(user: dict | None = Depends(get_optional_user)) -> dict | None:
    """Tài khoản được chat, hoặc None cho khách khi GUEST_CHAT_ENABLED bật."""
    if user is None:
        if settings.guest_chat_enabled:
            return None
        raise HTTPException(status_code=401, detail="Not authenticated", headers=AUTH_HEADERS)
    if user['chat_blocked']:
        raise HTTPException(status_code=403, detail="Chat access blocked", headers=AUTH_HEADERS)
    return user


def require_discord_bot(request: Request) -> None:
    key = settings.discord_bot_api_key.get_secret_value()
    if not key or not settings.discord_guild_id:
        raise HTTPException(status_code=503, detail="Discord bot is disabled", headers=AUTH_HEADERS)
    authorization = request.headers.get("authorization", "")
    if not compare_digest(authorization.encode(), f"Bearer {key}".encode()):
        raise HTTPException(status_code=401, detail="Not authenticated", headers=AUTH_HEADERS)


def get_connection():
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            connection.execute(text("SET LOCAL statement_timeout = '5s'"))
            yield connection
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail="PostgreSQL unavailable") from error
