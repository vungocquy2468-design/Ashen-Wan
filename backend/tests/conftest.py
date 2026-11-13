import csv
import hashlib

import pytest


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
