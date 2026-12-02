import csv
import hashlib

import pytest


@pytest.fixture
def media_manifest(tmp_path):
    from io import BytesIO
    from PIL import Image
    from app.ingest.media import FIELDS

    root = tmp_path / 'media'
    (root / 'images').mkdir(parents=True)
    output = BytesIO()
    Image.new('RGB', (32, 24), 'gold').save(output, format='PNG')
    payload = output.getvalue()
    digest = hashlib.sha256(payload).hexdigest()
    row = {'table_name': 'items', 'entity_id': 'a' * 64,
           'source_page_url': 'https://darksouls3.wikidot.com/tool:estus-shard',
           'original_image_url': 'https://darksouls3.wdfiles.com/local--files/image.png',
           'local_path': f'images/{digest}.png', 'kind': 'entity', 'caption': 'Ảnh Estus Shard',
           'credit': 'Test fixture', 'rights_note': 'Generated for tests', 'content_hash': digest,
           'mime_type': 'image/png', 'byte_size': str(len(payload)), 'width': '32', 'height': '24',
           'review_status': 'approved'}
    row['image_id'] = hashlib.sha256('\n'.join(row[k] for k in ('table_name', 'entity_id', 'kind', 'content_hash')).encode()).hexdigest()
    (root / row['local_path']).write_bytes(payload)

    def save(rows):
        with (root / 'entity_images.csv').open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, quoting=csv.QUOTE_ALL)
            writer.writeheader()
            writer.writerows(rows)
    save([row])
    return root, row, payload, save


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def dataset(tmp_path):
    (tmp_path / "_reports").mkdir()
    write_csv(tmp_path / "example.csv", [{"entity_id": "sample", "damage": "N/A", "note": ""}])
    digest = hashlib.sha256((tmp_path / "example.csv").read_bytes()).hexdigest()
    write_csv(tmp_path / "_reports/source_manifest.csv", [{"relative_path": "example.csv", "processed_sha256": digest}])
    write_csv(tmp_path / "rag_entities.csv", [{
        "table_name": "example", "entity_id": "sample", "entity_name": "Sample", "chunk_count": "1",
        "parent_table": "", "parent_entity_id": "", "canonical_table": "example", "canonical_entity_id": "sample",
    }])
    write_csv(tmp_path / "rag_chunks.csv", [{
        "chunk_id": "chunk", "table_name": "example", "entity_id": "sample", "section": "lore",
        "context_group_id": "context", "text": "Sample text", "source_url": "https://example.com", "token_count": "2",
        "content_hash": hashlib.sha256(b"Sample text").hexdigest(),
    }])
    write_csv(tmp_path / "rag_relations.csv", [{
        "relation_id": "relation", "from_table": "example", "from_entity_id": "sample", "relation": "view_of",
        "to_table": "example", "to_entity_id": "sample", "group_id": "",
    }])
    return tmp_path
