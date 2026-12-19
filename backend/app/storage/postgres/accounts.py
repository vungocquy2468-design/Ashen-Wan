"""Account/session persistence. Callers own the transaction; never accept raw session tokens."""
from datetime import datetime
from typing import Literal

from sqlalchemy import delete, func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Connection

from app.storage.postgres.models import sessions, users

PUBLIC_COLUMNS = (users.c.user_id, users.c.display_name, users.c.avatar_url, users.c.chat_blocked)


def upsert_user(connection: Connection, provider: Literal['google', 'discord'], profile: dict[str, str | None]) -> dict:
    statement = pg_insert(users).values(provider=provider, **profile)
    statement = statement.on_conflict_do_update(
        constraint="uq_users_provider_account",
        set_={"display_name": statement.excluded.display_name, "avatar_url": statement.excluded.avatar_url,
              "last_login_at": func.now()})
    return dict(connection.execute(statement.returning(*PUBLIC_COLUMNS)).mappings().one())


def add_session(connection: Connection, digest: str, user_id: int, expires_at: datetime) -> None:
    connection.execute(delete(sessions).where(sessions.c.expires_at <= func.now()))
    connection.execute(insert(sessions).values(token_hash=digest, user_id=user_id, expires_at=expires_at))


def session_user(connection: Connection, digest: str) -> dict | None:
    statement = select(*PUBLIC_COLUMNS, users.c.provider, users.c.provider_user_id).join(
        sessions, users.c.user_id == sessions.c.user_id).where(
        sessions.c.token_hash == digest, sessions.c.expires_at > func.now())
    row = connection.execute(statement).mappings().one_or_none()
    return dict(row) if row else None


def discord_user(connection: Connection, subject: str) -> dict | None:
    row = connection.execute(select(*PUBLIC_COLUMNS).where(
        users.c.provider == 'discord', users.c.provider_user_id == subject)).mappings().one_or_none()
    return dict(row) if row else None


def remove_session(connection: Connection, digest: str) -> None:
    connection.execute(delete(sessions).where(sessions.c.token_hash == digest))
