import csv
import pytest
from app.ingest import media_catalog as catalog
from app.ingest import media


def test_catalog_only_collects_roots_in_selected_groups(tmp_path, monkeypatch):
    data = tmp_path / 'data'
    data.mkdir()
    rows = [dict(table_name=table, entity_id=key, entity_name=key, canonical_table=table,
                 canonical_entity_id=canonical, parent_entity_id=parent, source_url='https://darksouls3.wikidot.com/x')
            for table, key, canonical, parent in [('items', 'a', 'a', ''), ('items', 'view', 'a', 'a'),
                ('weapons', 'b', 'b', ''), ('locations', 'c', 'c', '')]]
    with (data / 'rag_entities.csv').open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    assert [r['entity_id'] for r in catalog.targets(data, ['items'])] == ['a']
    assert len(catalog.targets(data)) == 3


@pytest.mark.parametrize('table', ['character_stats', 'classes', 'covenant_ranks', 'covenants', 'endings',
                                 'enemies', 'gifts', 'infusions', 'locations', 'objects', 'prologue',
                                 'quests', 'reinforcement', 'soul_transposition', 'stat_modifiers'])
def test_catalog_accepts_each_remaining_root_table(tmp_path, table):
    rows = [dict(table_name=table, entity_id='root', entity_name='Root', canonical_table=table,
                 canonical_entity_id='root', parent_entity_id='', source_url='https://darksouls3.wikidot.com/x')]
    with (tmp_path / 'rag_entities.csv').open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    assert catalog.targets(tmp_path, [table]) == rows


def test_batch_records_missing_errors_and_pending_without_approval(tmp_path, monkeypatch):
    entities = [dict(table_name='items', entity_id=k, entity_name=k, source_url='https://darksouls3.wikidot.com/x')
                for k in ['missing', 'error', 'ok']]
    def collect(client, entity, root, caption):
        if entity['entity_id'] == 'error': raise ValueError('Invalid candidate')
        return ([], []) if entity['entity_id'] == 'missing' else ([{'url': 'https://darksouls3.wdfiles.com/x'}], [{'image_id': 'new', 'review_status': 'pending'}])
    monkeypatch.setattr(catalog, 'collect_entity_images', collect)
    progress = []
    result = catalog.collect_catalog(None, tmp_path, entities, delay=0, progress=lambda rows: progress.append(len(rows)))
    assert [r['status'] for r in result] == ['missing', 'error', 'pending']
    assert result[2]['image_ids'] == ['new']
    assert progress == [1, 2, 3]


def test_existing_approved_is_validated_and_skipped_without_network(media_manifest, monkeypatch):
    root, row, _, _ = media_manifest
    monkeypatch.setattr(catalog, 'collect_entity_images', lambda *args: (_ for _ in ()).throw(AssertionError('No HTTP')))
    entity = {'table_name':row['table_name'], 'entity_id':row['entity_id'], 'entity_name':'Existing',
              'source_url':row['source_page_url']}
    before = (root / 'entity_images.csv').read_bytes()
    [result] = catalog.collect_catalog(None, root, [entity], delay=0)
    assert result['status'] == 'approved' and result['image_ids'] == [row['image_id']]
    assert (root / 'entity_images.csv').read_bytes() == before


def test_existing_mapping_for_different_source_is_an_error(media_manifest):
    root, row, _, _ = media_manifest
    entity = {'table_name': row['table_name'], 'entity_id': row['entity_id'], 'entity_name': 'Changed',
              'source_url': 'https://darksouls3.wikidot.com/changed'}
    [result] = catalog.collect_catalog(None, root, [entity], delay=0)
    assert result['status'] == 'error'


def test_report_counts_missing_and_unprocessed_separately(tmp_path):
    entities = [{'table_name': 'weapons'}, {'table_name': 'weapons'}, {'table_name': 'items'}]
    results = [{'table_name': 'weapons', 'status': 'missing'}]
    path = tmp_path / 'report.json'
    report = catalog.write_report(path, entities, results)
    assert report['targets'] == 3 and report['processed'] == 1
    assert report['groups']['weapons'] == {'total': 2, 'missing': 1}
    assert report['groups']['items'] == {'total': 1}
    assert path.exists() and not path.with_suffix('.json.tmp').exists()


def test_bulk_review_requires_explicit_ids_and_is_atomic(media_manifest):
    root, row, _, save = media_manifest
    save([{**row, 'review_status': 'pending', 'credit': '', 'rights_note': ''}])
    entity = {'table_name': row['table_name'], 'entity_id': row['entity_id'], 'source_url': row['source_page_url']}
    before = (root / 'entity_images.csv').read_bytes()
    with pytest.raises(ValueError, match='Unknown'):
        media.review_images(root, {row['image_id']: 'approved', 'missing': 'approved'}, 'Credit', 'Rights', entities=[entity])
    assert (root / 'entity_images.csv').read_bytes() == before
    result = media.review_images(root, {row['image_id']: 'approved'}, 'Credit', 'Rights', entities=[entity])
    assert result[0]['review_status'] == 'approved'
    assert media.read_manifest(root)[0]['credit'] == 'Credit'
    media.review_images(root, {row['image_id']: 'rejected'}, 'Credit', 'Blank source image', entities=[entity])
    assert media.read_manifest(root)[0]['review_status'] == 'rejected'
