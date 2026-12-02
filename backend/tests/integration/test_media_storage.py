import os
import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import func, insert, inspect, select, text, update
from sqlalchemy.exc import IntegrityError

from app.ingest.media_import import import_images
from app.storage.postgres.connection import get_engine
from app.storage.postgres.media import find_images_for_entity, get_image
from app.storage.postgres.models import entities, entity_images

pytestmark = pytest.mark.skipif(os.getenv('TEST_POSTGRES') != '1', reason='Set TEST_POSTGRES=1')


@pytest.fixture
def connection(media_manifest):
    _, row, _, _ = media_manifest
    engine = get_engine()
    with engine.connect() as connection:
        transaction = connection.begin()
        # Test-owned entity; every write is rolled back, including imports.
        row['entity_id'] = uuid4().hex * 2
        connection.execute(insert(entities).values(table_name='items', entity_id=row['entity_id'], name='Media test',
                           canonical_table='items', canonical_entity_id=row['entity_id'], chunk_count=0,
                           metadata={'source_url': row['source_page_url'], 'record_role': 'entity_or_rule'}))
        from hashlib import sha256
        row['image_id'] = sha256('\n'.join(row[k] for k in ('table_name', 'entity_id', 'kind', 'content_hash')).encode()).hexdigest()
        media_manifest[3]([row])
        try:
            yield connection
        finally:
            transaction.rollback()
    engine.dispose()


def test_import_repeat_update_and_revocation(connection, media_manifest):
    root, row, _, save = media_manifest
    for _ in range(2):
        assert import_images(connection, root)['rows'] == 1
    count = connection.scalar(select(func.count()).select_from(entity_images).where(entity_images.c.image_id == row['image_id']))
    assert count == 1
    assert get_image(connection, row['image_id'])['caption'] == row['caption']
    save([{**row, 'caption': 'Chú thích mới', 'review_status': 'rejected'}])
    import_images(connection, root)
    assert get_image(connection, row['image_id']) is None
    stored = connection.execute(select(entity_images).where(entity_images.c.image_id == row['image_id'])).mappings().one()
    assert stored['caption'] == 'Chú thích mới'
    assert stored['review_status'] == 'rejected'


def test_import_rejects_wrong_entity_before_any_write(connection, media_manifest):
    root, row, _, save = media_manifest
    save([{**row, 'source_page_url': row['source_page_url'] + '-wrong'}])
    with pytest.raises(ValueError, match='source'):
        import_images(connection, root)
    assert get_image(connection, row['image_id']) is None


def test_lookup_uses_canonical_and_detail_parent(connection, media_manifest):
    root, row, _, _ = media_manifest
    import_images(connection, root)
    for role, canonical in [('view', row['entity_id']), ('detail', None)]:
        key = uuid4().hex * 2
        connection.execute(insert(entities).values(table_name='items', entity_id=key, name=role, chunk_count=0,
                           canonical_table='items', canonical_entity_id=canonical or key,
                           parent_table='items', parent_entity_id=row['entity_id'], metadata={'record_role': role}))
        found = find_images_for_entity(connection, 'items', key)
        assert [item['image_id'] for item in found] == [row['image_id']]
        assert found[0]['entity_name'] == 'Media test'


def test_lookup_cycle_is_bounded(connection, media_manifest):
    _, row, _, _ = media_manifest
    key = uuid4().hex * 2
    connection.execute(insert(entities).values(table_name='items', entity_id=key, name='cycle', chunk_count=0,
                       canonical_table='items', canonical_entity_id=row['entity_id'], metadata={}))
    connection.execute(update(entities).where(entities.c.entity_id == row['entity_id']).values(canonical_entity_id=key))
    assert find_images_for_entity(connection, 'items', key) == []


def test_database_enforces_entity_foreign_key(connection, media_manifest):
    root, row, _, _ = media_manifest
    import_images(connection, root)
    with pytest.raises(IntegrityError):
        with connection.begin_nested():
            connection.execute(update(entity_images).where(entity_images.c.image_id == row['image_id']).values(entity_id='missing'))


def test_pending_and_empty_import_do_not_publish_or_delete(connection, media_manifest):
    root, row, _, save = media_manifest
    save([{**row, 'review_status': 'pending', 'credit': '', 'rights_note': ''}])
    import_images(connection, root)
    assert get_image(connection, row['image_id']) is None
    assert find_images_for_entity(connection, 'items', row['entity_id']) == []
    save([])
    assert import_images(connection, root)['rows'] == 0
    assert connection.scalar(select(func.count()).select_from(entity_images).where(entity_images.c.image_id == row['image_id'])) == 1


def test_changed_immutable_mapping_is_rejected(connection, media_manifest):
    root, row, _, save = media_manifest
    import_images(connection, root)
    save([{**row, 'original_image_url': 'https://darksouls3.wdfiles.com/other.png'}])
    with pytest.raises(ValueError, match='Immutable'):
        import_images(connection, root)
    assert get_image(connection, row['image_id'])['original_image_url'] == row['original_image_url']


def test_missing_entity_rejected_without_writing(connection, media_manifest):
    from hashlib import sha256
    root, row, _, save = media_manifest
    missing = {**row, 'entity_id': uuid4().hex * 2}
    missing['image_id'] = sha256('\n'.join(missing[k] for k in ('table_name', 'entity_id', 'kind', 'content_hash')).encode()).hexdigest()
    save([row, missing])
    with pytest.raises(ValueError, match='entity'):
        import_images(connection, root)
    assert get_image(connection, row['image_id']) is None


def test_migration_round_trip_in_transaction_owned_schema(connection):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    schema = 'media_test_' + uuid4().hex
    connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    connection.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
    connection.execute(text('CREATE TABLE entities (table_name text, entity_id text, PRIMARY KEY(table_name, entity_id))'))
    path = Path(__file__).resolve().parents[2] / 'migrations/versions/c6f2b9a4d831_entity_images.py'
    spec = importlib.util.spec_from_file_location('media_migration', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()
        columns = {column['name'] for column in inspect(connection).get_columns('entity_images', schema=schema)}
        assert columns == set(entity_images.c.keys())
        assert len(inspect(connection).get_foreign_keys('entity_images', schema=schema)) == 1
        migration.downgrade()
    assert not inspect(connection).has_table('entity_images', schema=schema)
    assert inspect(connection).has_table('entity_images', schema='public')


def test_answer_images_merge_canonical_and_view_sources(connection, media_manifest, monkeypatch):
    from app.api.schemas.source import Source
    from app.config import settings
    from app.services.answer_images import images_for_sources
    root, row, _, _ = media_manifest
    monkeypatch.setattr(settings, 'media_dir', root)
    import_images(connection, root)
    view_id = uuid4().hex * 2
    connection.execute(insert(entities).values(table_name='items', entity_id=view_id, name='view', chunk_count=0,
                       canonical_table='items', canonical_entity_id=row['entity_id'],
                       parent_table='items', parent_entity_id=row['entity_id'], metadata={'record_role': 'view'}))
    sources = [Source(id=i, chunk_id=f'source-chunk-{i}', table_name='items', entity_id=identity,
                      entity_name='Media test', source_url=row['source_page_url'], text='Media test')
               for i, identity in enumerate([row['entity_id'], view_id], 1)]
    [image] = images_for_sources(connection, sources)
    assert image.source_ids == [1, 2] and image.image_id == row['image_id']
    assert image.entity_name == 'Media test'
    connection.execute(update(entity_images).where(entity_images.c.image_id == row['image_id']).values(review_status='rejected'))
    assert images_for_sources(connection, sources) == []
