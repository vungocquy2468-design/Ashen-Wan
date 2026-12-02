"""Add reviewed entity image mappings without changing knowledge tables."""
from alembic import op
import sqlalchemy as sa

revision = 'c6f2b9a4d831'
down_revision = '9a4c1e7b2d60'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'entity_images',
        sa.Column('image_id', sa.Text(), primary_key=True),
        sa.Column('table_name', sa.Text(), nullable=False),
        sa.Column('entity_id', sa.Text(), nullable=False),
        *[sa.Column(name, sa.Text(), nullable=False) for name in (
            'source_page_url', 'original_image_url', 'local_path', 'kind', 'caption', 'credit',
            'rights_note', 'content_hash', 'mime_type', 'review_status')],
        sa.Column('byte_size', sa.Integer(), nullable=False),
        sa.Column('width', sa.Integer(), nullable=False),
        sa.Column('height', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['table_name', 'entity_id'], ['entities.table_name', 'entities.entity_id'], name='fk_images_entity'),
        sa.CheckConstraint("image_id ~ '^[0-9a-f]{64}$' AND content_hash ~ '^[0-9a-f]{64}$'", name='ck_images_hashes'),
        sa.CheckConstraint("kind = 'entity'", name='ck_images_kind'),
        sa.CheckConstraint("review_status IN ('pending', 'approved', 'rejected')", name='ck_images_review'),
        sa.CheckConstraint("mime_type IN ('image/jpeg', 'image/png', 'image/webp')", name='ck_images_mime'),
        sa.CheckConstraint('byte_size BETWEEN 1 AND 5242880', name='ck_images_bytes'),
        sa.CheckConstraint('width BETWEEN 1 AND 8192 AND height BETWEEN 1 AND 8192 AND width * height <= 25000000', name='ck_images_dimensions'),
        sa.CheckConstraint('length(btrim(caption)) BETWEEN 1 AND 300', name='ck_images_caption'),
        sa.CheckConstraint("review_status <> 'approved' OR (length(btrim(credit)) > 0 AND length(btrim(rights_note)) > 0)", name='ck_images_credit'),
    )
    op.create_index('ix_images_entity', 'entity_images', ['table_name', 'entity_id'])


def downgrade() -> None:
    op.drop_index('ix_images_entity', table_name='entity_images')
    op.drop_table('entity_images')
