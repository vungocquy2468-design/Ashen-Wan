"""Persist the Discord ask switch for each configured server."""
from alembic import op
import sqlalchemy as sa

revision = "f1e3a9b7c204"
down_revision = "d4f8a1c6e295"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "discord_bot_settings",
        sa.Column("guild_id", sa.Text(), primary_key=True),
        sa.Column("ask_enabled", sa.Boolean(), nullable=False),
        sa.CheckConstraint("guild_id ~ '^[1-9][0-9]{0,19}$'", name="ck_discord_bot_guild_id"),
    )


def downgrade() -> None:
    op.drop_table("discord_bot_settings")
