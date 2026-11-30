"""enable pg_trgm for fuzzy entity name lookup"""
from alembic import op

revision = '7d2e9a1c3b5f'
down_revision = '4bc9fdc599f6'
branch_labels = None
depends_on = None


def upgrade():
    # pg_trgm so tên gần đúng (gõ sai chính tả) theo bộ ba ký tự.
    # Không tạo index trigram: truy vấn tìm tên ngắn nằm trong câu dài, chiều này index GIN không hỗ trợ;
    # quét ~1.400 tên khác nhau chỉ mất vài chục ms.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")


def downgrade():
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
