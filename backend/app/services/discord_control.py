from typing import Literal

from sqlalchemy.engine import Engine

from app.storage.postgres import discord_bot


def ask_enabled(engine: Engine, guild_id: str) -> bool:
    with engine.connect() as connection:
        return discord_bot.ask_enabled(connection, guild_id)


def control_ask(engine: Engine, guild_id: str, action: Literal["on", "off", "status"]) -> bool:
    if action == "status":
        return ask_enabled(engine, guild_id)
    with engine.begin() as connection:
        return discord_bot.set_ask_enabled(connection, guild_id, action == "on")
