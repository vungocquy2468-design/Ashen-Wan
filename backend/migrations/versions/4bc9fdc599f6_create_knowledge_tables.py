"""create knowledge tables"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '4bc9fdc599f6'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('entities',
    sa.Column('table_name', sa.Text(), nullable=False),
    sa.Column('entity_id', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('parent_table', sa.Text(), nullable=True),
    sa.Column('parent_entity_id', sa.Text(), nullable=True),
    sa.Column('canonical_table', sa.Text(), nullable=True),
    sa.Column('canonical_entity_id', sa.Text(), nullable=True),
    sa.Column('chunk_count', sa.Integer(), nullable=False),
    sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.CheckConstraint('chunk_count >= 0', name='ck_entities_chunk_count'),
    sa.ForeignKeyConstraint(['canonical_table', 'canonical_entity_id'], ['entities.table_name', 'entities.entity_id'], name='fk_entities_canonical', initially='DEFERRED', deferrable=True, match='FULL'),
    sa.ForeignKeyConstraint(['parent_table', 'parent_entity_id'], ['entities.table_name', 'entities.entity_id'], name='fk_entities_parent', initially='DEFERRED', deferrable=True, match='FULL'),
    sa.PrimaryKeyConstraint('table_name', 'entity_id')
    )
    op.create_index('ix_entities_name', 'entities', [sa.literal_column('lower(name)')], unique=False)
    op.create_table('chunks',
    sa.Column('chunk_id', sa.Text(), nullable=False),
    sa.Column('table_name', sa.Text(), nullable=False),
    sa.Column('entity_id', sa.Text(), nullable=False),
    sa.Column('section', sa.Text(), nullable=False),
    sa.Column('context_group_id', sa.Text(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('source_url', sa.Text(), nullable=False),
    sa.Column('token_count', sa.Integer(), nullable=False),
    sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.CheckConstraint('token_count > 0 AND length(text) > 0', name='ck_chunks_content'),
    sa.ForeignKeyConstraint(['table_name', 'entity_id'], ['entities.table_name', 'entities.entity_id'], name='fk_chunks_entity'),
    sa.PrimaryKeyConstraint('chunk_id')
    )
    op.create_index('ix_chunks_context', 'chunks', ['context_group_id'], unique=False)
    op.create_index('ix_chunks_entity_section', 'chunks', ['table_name', 'entity_id', 'section'], unique=False)
    op.create_table('facts',
    sa.Column('table_name', sa.Text(), nullable=False),
    sa.Column('entity_id', sa.Text(), nullable=False),
    sa.Column('data', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.ForeignKeyConstraint(['table_name', 'entity_id'], ['entities.table_name', 'entities.entity_id'], name='fk_facts_entity'),
    sa.PrimaryKeyConstraint('table_name', 'entity_id')
    )
    op.create_table('relations',
    sa.Column('relation_id', sa.Text(), nullable=False),
    sa.Column('from_table', sa.Text(), nullable=False),
    sa.Column('from_entity_id', sa.Text(), nullable=False),
    sa.Column('relation', sa.Text(), nullable=False),
    sa.Column('to_table', sa.Text(), nullable=False),
    sa.Column('to_entity_id', sa.Text(), nullable=False),
    sa.Column('group_id', sa.Text(), nullable=False),
    sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.ForeignKeyConstraint(['from_table', 'from_entity_id'], ['entities.table_name', 'entities.entity_id'], name='fk_relations_from'),
    sa.ForeignKeyConstraint(['to_table', 'to_entity_id'], ['entities.table_name', 'entities.entity_id'], name='fk_relations_to'),
    sa.PrimaryKeyConstraint('relation_id')
    )
    op.create_index('ix_relations_from', 'relations', ['from_table', 'from_entity_id', 'relation'], unique=False)
    op.create_index('ix_relations_to', 'relations', ['to_table', 'to_entity_id', 'relation'], unique=False)


def downgrade():
    op.drop_index('ix_relations_to', table_name='relations')
    op.drop_index('ix_relations_from', table_name='relations')
    op.drop_table('relations')
    op.drop_table('facts')
    op.drop_index('ix_chunks_entity_section', table_name='chunks')
    op.drop_index('ix_chunks_context', table_name='chunks')
    op.drop_table('chunks')
    op.drop_index('ix_entities_name', table_name='entities')
    op.drop_table('entities')
