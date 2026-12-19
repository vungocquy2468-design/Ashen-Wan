import os
from secrets import randbelow

import pytest
from sqlalchemy import func, select

from app.storage.postgres.connection import get_engine
from app.storage.postgres.discord_bot import BotState, get_state, set_state
from app.storage.postgres.models import discord_bot_settings

pytestmark = pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Set TEST_POSTGRES=1")


def test_ask_switch_defaults_to_on_and_updates_single_guild_row():
    guild_id = str(10**18 + randbelow(10**18))
    engine = get_engine()
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                assert get_state(connection, guild_id) == BotState()
                assert set_state(connection, guild_id, bot_enabled=False) == BotState(False)
                assert set_state(connection, guild_id, chat_channel_id="456") == BotState(False, "456")
                assert get_state(connection, guild_id) == BotState(False, "456")
                assert set_state(connection, guild_id, bot_enabled=True) == BotState(True, "456")
                assert not get_state(connection, guild_id).ask_enabled
                assert set_state(connection, guild_id, chat_channel_id=None) == BotState()
                assert get_state(connection, guild_id).ask_enabled
                assert connection.scalar(select(func.count()).select_from(discord_bot_settings)
                                         .where(discord_bot_settings.c.guild_id == guild_id)) == 1
            finally:
                transaction.rollback()
    finally:
        engine.dispose()
