"""Durable guild-level switch for Discord questions."""
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection

from app.storage.postgres.models import discord_bot_settings


def ask_enabled(connection: Connection, guild_id: str) -> bool:
    enabled = connection.scalar(select(discord_bot_settings.c.ask_enabled).where(
        discord_bot_settings.c.guild_id == guild_id))
    return enabled if enabled is not None else True


def set_ask_enabled(connection: Connection, guild_id: str, enabled: bool) -> bool:
    statement = insert(discord_bot_settings).values(guild_id=guild_id, ask_enabled=enabled)
    statement = statement.on_conflict_do_update(
        index_elements=[discord_bot_settings.c.guild_id],
        set_={"ask_enabled": statement.excluded.ask_enabled},
    )
    return connection.execute(statement.returning(discord_bot_settings.c.ask_enabled)).scalar_one()
