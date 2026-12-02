"""Preserve starter identities and require coverage of every canonical root in the dataset."""
from pathlib import Path
import csv
from hashlib import sha256
import json

import pytest

from app.ingest.media import read_manifest, validate_image_record

MEDIA = Path(__file__).resolve().parents[3] / 'data/media'
TARGETS = [
    ('Estus Shard', 'f047433b6ac37068d4750bcea71e51c12fefd7a0c6896b6aaf3468cf86143e97', 'tool:estus-shard'),
    ('Farron Coal', 'e07dc18f3af082d338d7ff4d415fba62118e76ecd8cbc9cf16af7c94a328a475', 'key-item:farron-coal'),
    ("Sage's Coal", '7eab56beef36c544954b6f29fb8ff763bd70cbd4a7f242c0c4e3e32482e31577', 'key-item:sage-s-coal'),
    ("Giant's Coal", '5b08ecea675150c0cddf1f6ad348009e632df491d0537ec9d8ed4dc1c6e5f8ee', 'key-item:giant-s-coal'),
    ('Profaned Coal', '838f7d09f934e6f5065e7726208b96689199a5ee537a9b0b84d74a6059f01409', 'key-item:profaned-coal'),
    ('Undead Bone Shard', '0f976630484bb86c4956c0aac229aa2bcf41be91f02e473f5126806da688f464', 'tool:undead-bone-shard'),
]


@pytest.mark.parametrize('name,entity_id,page', TARGETS, ids=[row[0] for row in TARGETS])
def test_starter_image_has_reviewed_file_and_correct_identity(name, entity_id, page):
    rows = [row for row in read_manifest(MEDIA) if (row['table_name'], row['entity_id']) == ('items', entity_id)]
    assert len(rows) == 1, f'Expected one reviewed image for {name}'
    [row] = rows
    assert row['review_status'] == 'approved'
    assert row['source_page_url'] == f'https://darksouls3.wikidot.com/{page}'
    assert row['kind'] == 'entity' and name in row['caption']
    assert row['credit'].strip() and row['rights_note'].strip()
    validate_image_record(MEDIA, row)


def test_catalog_report_covers_all_targets_and_matches_published_images():
    report = json.loads((MEDIA / 'reports/catalog.json').read_text(encoding='utf-8'))
    assert report['processed'] == report['targets'] == len(report['records'])
    snapshot = json.loads((Path(__file__).parents[1] / 'fixtures/image_catalog_roots.json').read_text(encoding='utf-8'))
    roots = {tuple(key) for key in snapshot['roots']}
    assert len(roots) == len(snapshot['roots'])
    dataset = MEDIA.parent / 'categories_vs1/rag_entities.csv'
    if dataset.exists():
        # The game CSV is local-only; pin the published root set for clean checkouts as well.
        assert sha256(dataset.read_bytes()).hexdigest() == snapshot['source_sha256']
        with dataset.open(encoding='utf-8-sig', newline='') as stream:
            assert roots == {(row['table_name'], row['entity_id']) for row in csv.DictReader(stream)
                             if (row['table_name'], row['entity_id']) == (row['canonical_table'], row['canonical_entity_id'])
                             and not row['parent_entity_id']}
    assert {(row['table_name'], row['entity_id']) for row in report['records']} == roots
    published = [row for row in read_manifest(MEDIA) if row['review_status'] == 'approved']
    expected = {row['image_id'] for record in report['records'] if record['status'] == 'approved'
                for row in published if (row['table_name'], row['entity_id']) == (record['table_name'], record['entity_id'])}
    assert expected == {row['image_id'] for row in published}
    assert {'weapons', 'shields', 'armor', 'armor_sets', 'rings', 'spells', 'items', 'npcs', 'bosses'} <= {
        row['table_name'] for row in published}
    assert {row['table_name'] for row in published} == {
        row['table_name'] for row in report['records'] if row['status'] == 'approved'}
    for record in report['records']:
        matching = [row for row in published if (row['table_name'], row['entity_id']) == (record['table_name'], record['entity_id'])]
        assert bool(matching) == (record['status'] == 'approved')
        assert all(row['source_page_url'] == record['source_url'] for row in matching)
