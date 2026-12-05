from secrets import compare_digest
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from redis.exceptions import RedisError
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import engine
from app.config import settings
from app.services import auth_service as service
from app.services.oauth import OAuthError

router = APIRouter(prefix="/auth", tags=["auth"])
HEADERS = {"Cache-Control": "no-store", "Pragma": "no-cache", "Referrer-Policy": "no-referrer"}
UNAVAILABLE = (RedisError, SQLAlchemyError, OSError)


class User(BaseModel):
    user_id: str
    display_name: str
    avatar_url: str | None
    role: Literal["user", "admin"]


class Session(BaseModel):
    user: User
    csrf_token: str


def get_auth_engine() -> Engine:
    return engine


def _failure(status: int, detail: str):
    return HTTPException(status_code=status, detail=detail, headers=HEADERS)


def _cookie(response: Response, name: str, token: str, max_age: int):
    response.set_cookie(name, token, max_age=max_age, httponly=True,
                        secure=settings.auth_cookie_secure, samesite="lax", path="/")


def _clear(response: Response, name: str):
    response.delete_cookie(name, path="/", httponly=True,
                           secure=settings.auth_cookie_secure, samesite="lax")


@router.get("/config")
def config(response: Response) -> dict[str, bool]:
    response.headers.update(HEADERS)
    return {"google_enabled": settings.google_auth_enabled, "discord_enabled": settings.discord_auth_enabled}


@router.get("/{provider}/login")
def provider_login(provider: service.Provider):
    if not service.login_enabled(provider):
        raise _failure(503, "Login provider is not configured")
    try:
        url, browser = service.start_login(provider)
    except (*UNAVAILABLE, ValueError):
        raise _failure(503, "Login temporarily unavailable") from None
    response = RedirectResponse(url, status_code=303, headers=HEADERS)
    _cookie(response, settings.auth_flow_cookie, browser, service.oauth_state.TTL_SECONDS)
    return response


@router.get("/{provider}/callback")
def provider_callback(provider: service.Provider, request: Request, db: Engine = Depends(get_auth_engine)):
    problem, raw = None, None
    try:
        if not service.login_enabled(provider):
            raise OAuthError("unavailable")
        if any(len(request.query_params.getlist(key)) > 1 for key in ("state", "code", "error", "iss")):
            raise OAuthError("invalid")
        raw = service.finish_login(db, request.query_params.get("state", ""),
            request.cookies.get(settings.auth_flow_cookie), request.query_params.get("code"),
            request.query_params.get("error"), request.cookies.get(settings.auth_session_cookie),
            provider=provider, issuer=request.query_params.get('iss'))
    except OAuthError as error:
        problem = str(error) if str(error) in {"cancelled", "invalid", "unavailable"} else "invalid"
    except (*UNAVAILABLE, ValueError, KeyError):
        problem = "unavailable"
    target = settings.auth_public_origin + "/" + (f"?auth_error={problem}" if problem else "")
    response = RedirectResponse(target, status_code=303, headers=HEADERS)
    _clear(response, settings.auth_flow_cookie)
    if raw:
        _cookie(response, settings.auth_session_cookie, raw, settings.auth_session_ttl_seconds)
    return response


@router.get("/me", response_model=Session)
def me(request: Request, response: Response, db: Engine = Depends(get_auth_engine)):
    response.headers.update(HEADERS)
    raw = request.cookies.get(settings.auth_session_cookie)
    try:
        user = service.current_user(db, raw)
    except SQLAlchemyError:
        raise _failure(503, "Login temporarily unavailable") from None
    if not user:
        raise _failure(401, "Not authenticated")
    return {"user": user, "csrf_token": service.csrf_token(raw)}


@router.post("/logout", status_code=204)
def logout(request: Request, db: Engine = Depends(get_auth_engine)):
    if request.headers.get("origin") != settings.auth_public_origin:
        raise _failure(403, "Invalid request origin")
    raw = request.cookies.get(settings.auth_session_cookie)
    try:
        if service.current_user(db, raw) and not compare_digest(
                request.headers.get("x-csrf-token", "").encode(), service.csrf_token(raw).encode()):
            raise _failure(403, "Invalid CSRF token")
        service.logout(db, raw)
    except SQLAlchemyError:
        raise _failure(503, "Logout temporarily unavailable") from None
    response = Response(status_code=204, headers=HEADERS)
    _clear(response, settings.auth_session_cookie)
    _clear(response, settings.auth_flow_cookie)
    return response
