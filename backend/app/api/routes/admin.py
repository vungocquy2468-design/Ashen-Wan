from datetime import datetime
from secrets import compare_digest
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import AUTH_HEADERS, get_auth_engine, require_admin
from app.config import settings
from app.services import admin_accounts as service
from app.services import auth_service

def no_store(response: Response) -> None:
    response.headers.update(AUTH_HEADERS)


router = APIRouter(prefix='/admin/accounts', tags=['admin'], dependencies=[Depends(require_admin), Depends(no_store)])


class Account(BaseModel):
    user_id: str
    display_name: str
    provider: Literal['google', 'discord']
    role: Literal['user', 'admin']
    chat_blocked: bool
    created_at: datetime
    last_login_at: datetime


class Accounts(BaseModel):
    items: list[Account]
    total: int
    page: int
    page_size: int


class ChatAccess(BaseModel):
    model_config = ConfigDict(extra='forbid')
    chat_blocked: StrictBool


def require_admin_write(request: Request, user: dict = Depends(require_admin)) -> dict:
    raw = request.cookies.get(settings.auth_session_cookie)
    if request.headers.get('origin') != settings.auth_public_origin:
        raise HTTPException(403, 'Invalid request origin', headers=AUTH_HEADERS)
    if not auth_service.valid_token(raw) or not compare_digest(
        request.headers.get('x-csrf-token', '').encode(), auth_service.csrf_token(raw).encode()):
        raise HTTPException(403, 'Invalid CSRF token', headers=AUTH_HEADERS)
    return user


@router.get('', response_model=Accounts)
def accounts(page: Annotated[int, Query(ge=1, le=2147483647)] = 1,
             db: Engine = Depends(get_auth_engine)):
    try:
        return service.list_accounts(db, page)
    except SQLAlchemyError:
        raise HTTPException(503, 'Account management temporarily unavailable', headers=AUTH_HEADERS) from None


@router.put('/{user_id}/chat-access', response_model=Account, dependencies=[Depends(require_admin_write)])
def chat_access(user_id: Annotated[int, Path(ge=1, le=2**63 - 1)], body: ChatAccess,
                db: Engine = Depends(get_auth_engine)):
    try:
        return service.set_chat_access(db, user_id, body.chat_blocked)
    except service.AccountNotFound:
        raise HTTPException(404, 'Account not found', headers=AUTH_HEADERS) from None
    except service.AdminProtected:
        # 409 chứ không 403: web coi 403 là mất quyền quản trị và tải lại phiên.
        raise HTTPException(409, 'Admin chat access cannot be blocked', headers=AUTH_HEADERS) from None
    except SQLAlchemyError:
        raise HTTPException(503, 'Account management temporarily unavailable', headers=AUTH_HEADERS) from None
