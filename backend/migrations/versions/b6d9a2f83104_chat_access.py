"""Persist account chat access independently of login and admin rights."""
from alembic import op
import sqlalchemy as sa

revision = 'b6d9a2f83104'
down_revision = 'e3a7d5c2f108'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('chat_blocked', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column('users', 'chat_blocked')
