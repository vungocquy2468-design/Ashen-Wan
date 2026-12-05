"""Admin account operations without exposing provider identities or session data."""
import logging
from typing import Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.services.auth_service import account_role
from app.storage.postgres import admin_accounts as store

logger = logging.getLogger(__name__)


class AccountNotFound(Exception):
    pass


class AdminProtected(Exception):
    """Không khóa chat tài khoản admin, kể cả chính mình: tránh admin tự cắt quyền hoặc khóa lẫn nhau."""


def _public(row: dict) -> dict:
    row['role'] = account_role(row['provider'], row.pop('provider_user_id'))
    row['user_id'] = str(row['user_id'])
    return row


def list_accounts(engine: Engine, page: int, query: str | None = None,
                  provider: Literal['google', 'discord'] | None = None, blocked: bool | None = None) -> dict:
    with engine.connect().execution_options(isolation_level='REPEATABLE READ') as connection:
        with connection.begin():
            connection.execute(text('SET TRANSACTION READ ONLY'))
            connection.execute(text("SET LOCAL statement_timeout = '5s'"))
            result = store.list_accounts(connection, page, query, provider, blocked)
    result['items'] = [_public(row) for row in result['items']]
    return result


def list_actions(engine: Engine, page: int) -> dict:
    with engine.connect().execution_options(isolation_level='REPEATABLE READ') as connection:
        with connection.begin():
            connection.execute(text('SET TRANSACTION READ ONLY'))
            connection.execute(text("SET LOCAL statement_timeout = '5s'"))
            result = store.list_actions(connection, page)
    for row in result['items']:
        row['action_id'] = str(row['action_id'])
    return result


def set_chat_access(engine: Engine, admin_user_id: int, user_id: int, blocked: bool,
                    reason: str | None = None) -> dict:
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL statement_timeout = '5s'"))
        current = store.get_account(connection, user_id)
        if current is None:
            raise AccountNotFound()
        # Vẫn cho mở: admin bị khóa từ trước bản này phải gỡ được.
        if blocked and account_role(current['provider'], current['provider_user_id']) == 'admin':
            raise AdminProtected()
        row = current
        # Gửi lại cùng trạng thái không đổi gì và không ghi log, để log chỉ có thay đổi thật.
        if current['chat_blocked'] != blocked:
            row = store.set_chat_access(connection, user_id, blocked) or current
            store.add_action(connection, admin_user_id, user_id, blocked, reason)
        row |= store.usage_for(connection, user_id)
    return _public(row)


def count_question(engine: Engine, user_id: int) -> None:
    """Đếm câu hỏi cho thống kê; lỗi đếm không được chặn chat."""
    try:
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL statement_timeout = '2s'"))
            store.count_question(connection, user_id)
    except SQLAlchemyError as error:
        logger.warning('Chat usage not recorded: %s', type(error).__name__)
