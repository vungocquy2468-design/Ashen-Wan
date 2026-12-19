from typing import Literal

from sqlalchemy.engine import Engine

from app.storage.postgres import discord_bot


def get_state(engine: Engine, guild_id: str) -> discord_bot.BotState:
    with engine.connect() as connection:
        return discord_bot.get_state(connection, guild_id)


def control(engine: Engine, guild_id: str, action: Literal["on", "off", "status"],
            target: Literal["bot", "ask"], channel_id: str | None) -> discord_bot.BotState:
    if action == "status":
        return get_state(engine, guild_id)
    with engine.begin() as connection:
        if target == "bot":
            return discord_bot.set_state(connection, guild_id, bot_enabled=action == "on")
        return discord_bot.set_state(connection, guild_id, chat_channel_id=channel_id if action == "off" else None)
