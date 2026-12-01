"""full-text index on chunks.text for the agent keyword/hybrid search tool"""
from alembic import op

revision = '9a4c1e7b2d60'
down_revision = '7d2e9a1c3b5f'
branch_labels = None
depends_on = None


def upgrade():
    # Index trên biểu thức, không thêm cột: truy vấn phải dùng đúng to_tsvector('english', text).
    # Dữ liệu là tiếng Anh; agent tự viết truy vấn tìm kiếm bằng tiếng Anh.
    op.execute("CREATE INDEX IF NOT EXISTS ix_chunks_text_fts ON chunks USING gin (to_tsvector('english', text))")


def downgrade():
    op.execute("DROP INDEX IF EXISTS ix_chunks_text_fts")
