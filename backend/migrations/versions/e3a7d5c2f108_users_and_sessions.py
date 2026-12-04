"""Add login accounts (with role) and server-side sessions; knowledge tables stay untouched."""
from alembic import op
import sqlalchemy as sa

revision = 'e3a7d5c2f108'
down_revision = 'c6f2b9a4d831'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'users',
        sa.Column('user_id', sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column('provider', sa.Text(), nullable=False),
        sa.Column('provider_user_id', sa.Text(), nullable=False),
        sa.Column('display_name', sa.Text(), nullable=False),
        sa.Column('avatar_url', sa.Text()),
        sa.Column('role', sa.Text(), nullable=False, server_default='user'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('provider', 'provider_user_id', name='uq_users_provider_account'),
        sa.CheckConstraint("provider IN ('google', 'discord')", name='ck_users_provider'),
        sa.CheckConstraint("role IN ('user', 'admin')", name='ck_users_role'),
        sa.CheckConstraint('length(btrim(display_name)) BETWEEN 1 AND 100', name='ck_users_display_name'),
    )
    op.create_table(
        'sessions',
        sa.Column('token_hash', sa.Text(), primary_key=True),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.user_id'], name='fk_sessions_user', ondelete='CASCADE'),
        sa.CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name='ck_sessions_token_hash'),
        sa.CheckConstraint('expires_at > created_at', name='ck_sessions_expiry'),
    )
    op.create_index('ix_sessions_user', 'sessions', ['user_id'])


def downgrade() -> None:
    op.drop_index('ix_sessions_user', table_name='sessions')
    op.drop_table('sessions')
    op.drop_table('users')
