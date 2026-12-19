import os
from secrets import randbelow

import pytest
from sqlalchemy import func, select

from app.storage.postgres.connection import get_engine
from app.storage.postgres.discord_bot import ask_enabled, set_ask_enabled
from app.storage.postgres.models import discord_bot_settings

pytestmark = pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Set TEST_POSTGRES=1")


def test_ask_switch_defaults_to_on_and_updates_single_guild_row():
    guild_id = str(10**18 + randbelow(10**18))
    engine = get_engine()
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                assert ask_enabled(connection, guild_id)
                assert set_ask_enabled(connection, guild_id, False) is False
                assert ask_enabled(connection, guild_id) is False
                assert set_ask_enabled(connection, guild_id, True) is True
                assert ask_enabled(connection, guild_id) is True
                assert connection.scalar(select(func.count()).select_from(discord_bot_settings)
                                         .where(discord_bot_settings.c.guild_id == guild_id)) == 1
            finally:
                transaction.rollback()
    finally:
        engine.dispose()
