"""Admin action log, daily chat question counts; drop the unused users.role column."""
from alembic import op
import sqlalchemy as sa

revision = 'd4f8a1c6e295'
down_revision = 'b6d9a2f83104'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'admin_actions',
        sa.Column('action_id', sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column('admin_user_id', sa.BigInteger()),
        sa.Column('target_user_id', sa.BigInteger()),
        sa.Column('action', sa.Text(), nullable=False),
        sa.Column('reason', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['admin_user_id'], ['users.user_id'], name='fk_admin_actions_admin', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['target_user_id'], ['users.user_id'], name='fk_admin_actions_target', ondelete='SET NULL'),
        sa.CheckConstraint("action IN ('block_chat', 'unblock_chat')", name='ck_admin_actions_action'),
        sa.CheckConstraint('reason IS NULL OR length(btrim(reason)) BETWEEN 1 AND 200', name='ck_admin_actions_reason'),
    )
    op.create_index('ix_admin_actions_created', 'admin_actions', ['created_at', 'action_id'])
    op.create_table(
        'chat_usage',
        sa.Column('user_id', sa.BigInteger(), primary_key=True),
        sa.Column('day', sa.Date(), primary_key=True),
        sa.Column('questions', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.user_id'], name='fk_chat_usage_user', ondelete='CASCADE'),
        sa.CheckConstraint('questions > 0', name='ck_chat_usage_questions'),
    )
    # Quyền admin chỉ tính từ ADMIN_DISCORD_IDS; cột role chưa từng cấp quyền nên bỏ để khỏi nhầm.
    op.drop_constraint('ck_users_role', 'users', type_='check')
    op.drop_column('users', 'role')


def downgrade() -> None:
    op.add_column('users', sa.Column('role', sa.Text(), nullable=False, server_default='user'))
    op.create_check_constraint('ck_users_role', 'users', "role IN ('user', 'admin')")
    op.drop_table('chat_usage')
    op.drop_index('ix_admin_actions_created', table_name='admin_actions')
    op.drop_table('admin_actions')
