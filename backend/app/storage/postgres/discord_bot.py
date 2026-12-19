"""The original ask_enabled column is the master switch for both input modes."""
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection

from app.storage.postgres.models import discord_bot_settings


@dataclass(frozen=True)
class BotState:
    bot_enabled: bool = True
    chat_channel_id: str | None = None

    @property
    def ask_enabled(self) -> bool:
        return self.bot_enabled and self.chat_channel_id is None


def get_state(connection: Connection, guild_id: str) -> BotState:
    table = discord_bot_settings
    row = connection.execute(select(table.c.ask_enabled, table.c.chat_channel_id).where(
        table.c.guild_id == guild_id)).one_or_none()
    return BotState(*row) if row else BotState()


def set_state(connection: Connection, guild_id: str, *, bot_enabled: bool | None = None,
              chat_channel_id: str | None = None) -> BotState:
    table = discord_bot_settings
    statement = insert(table).values(guild_id=guild_id, ask_enabled=True if bot_enabled is None else bot_enabled,
                                     chat_channel_id=chat_channel_id)
    # Update just the requested switch, even if another admin changed the other one concurrently.
    changes = {"chat_channel_id": chat_channel_id} if bot_enabled is None else {"ask_enabled": bot_enabled}
    statement = statement.on_conflict_do_update(
        index_elements=[table.c.guild_id], set_=changes,
    )
    row = connection.execute(statement.returning(table.c.ask_enabled, table.c.chat_channel_id)).one()
    return BotState(*row)
