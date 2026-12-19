"""Select a single direct chat channel independently of the guild's on/off switch."""
from alembic import op
import sqlalchemy as sa

revision = "62ebf81e9dc4"
down_revision = "f1e3a9b7c204"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("discord_bot_settings", sa.Column("chat_channel_id", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("discord_bot_settings", "chat_channel_id")
