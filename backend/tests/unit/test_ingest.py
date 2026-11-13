import pytest

from app.ingest.readers import read_csv, validate_dataset
from conftest import write_csv


def test_valid_snapshot_keeps_raw_values(dataset):
    assert validate_dataset(dataset)["counts"] == {"entities": 1, "chunks": 1, "relations": 1, "facts": 1}
    assert list(read_csv(dataset / "example.csv"))[0] == {"entity_id": "sample", "damage": "N/A", "note": ""}


@pytest.mark.parametrize("filename,field,value,error", [
    ("rag_chunks.csv", "text", "changed", "content hash"),
    ("rag_chunks.csv", "entity_id", "missing", "Invalid chunk"),
    ("rag_entities.csv", "chunk_count", "2", "chunk counts"),
    ("rag_entities.csv", "parent_table", "example", "Incomplete parent"),
    ("rag_relations.csv", "to_entity_id", "missing", "relation endpoint"),
])
def test_rejects_invalid_snapshot(dataset, filename, field, value, error):
    rows = list(read_csv(dataset / filename))
    rows[0][field] = value
    write_csv(dataset / filename, rows)
    with pytest.raises(ValueError, match=error):
        validate_dataset(dataset)


def test_rejects_duplicate_ids(dataset):
    rows = list(read_csv(dataset / "rag_entities.csv"))
    write_csv(dataset / "rag_entities.csv", rows + rows)
    with pytest.raises(ValueError, match="duplicate ID"):
        validate_dataset(dataset)


def test_rejects_changed_category(dataset):
    (dataset / "example.csv").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Category hash mismatch"):
        validate_dataset(dataset)
