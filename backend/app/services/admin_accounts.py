"""Admin account operations without exposing provider identities or session data."""
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.services.auth_service import account_role
from app.storage.postgres import admin_accounts as store


class AccountNotFound(Exception):
    pass


def _public(row: dict) -> dict:
    row['role'] = account_role(row['provider'], row.pop('provider_user_id'))
    row['user_id'] = str(row['user_id'])
    return row


def list_accounts(engine: Engine, page: int) -> dict:
    with engine.connect().execution_options(isolation_level='REPEATABLE READ') as connection:
        with connection.begin():
            connection.execute(text('SET TRANSACTION READ ONLY'))
            connection.execute(text("SET LOCAL statement_timeout = '5s'"))
            result = store.list_accounts(connection, page)
    result['items'] = [_public(row) for row in result['items']]
    return result


def set_chat_access(engine: Engine, user_id: int, blocked: bool) -> dict:
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL statement_timeout = '5s'"))
        row = store.set_chat_access(connection, user_id, blocked)
        if row is None:
            raise AccountNotFound()
    return _public(row)
