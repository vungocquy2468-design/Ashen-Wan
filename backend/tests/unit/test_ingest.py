import pytest

from app.ingest.pipeline import ingest
from app.ingest.readers import read_csv, validate_dataset
from conftest import write_csv


def test_valid_snapshot_keeps_raw_values(dataset):
    assert validate_dataset(dataset)["counts"] == {"entities": 1, "chunks": 1, "relations": 1, "facts": 1}
    assert list(read_csv(dataset / "example.csv"))[0] == {"entity_id": "sample", "damage": "N/A", "note": ""}


def test_validate_ingest_includes_reviewed_media_when_present(dataset, media_manifest):
    root, _, _, _ = media_manifest
    result = ingest(dataset, validate_only=True, media_dir=root)
    assert result == {"entities": 1, "chunks": 1, "relations": 1, "facts": 1, "images": {"rows": 1}}


def test_validate_ingest_skips_missing_optional_media(dataset, tmp_path):
    result = ingest(dataset, validate_only=True, media_dir=tmp_path / "missing-media")
    assert result["images"]["status"] == "skipped"
    assert result["chunks"] == 1
    assert "images" not in ingest(dataset, validate_only=True)


def test_validate_ingest_rejects_corrupt_media_when_manifest_exists(dataset, media_manifest):
    root, row, _, _ = media_manifest
    (root / row["local_path"]).write_bytes(b"invalid")
    with pytest.raises(ValueError):
        ingest(dataset, validate_only=True, media_dir=root)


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


def test_pandas_preserves_strings(tmp_path):
    path = tmp_path / "values.csv"
    values = ["", "N/A", "NA", "NaN", "NULL", "None", "0012", "+10", "15.00%",
              "  giữ khoảng trắng  ", 'dấu phẩy, và "ngoặc kép"', "hai\ndòng", "日本語"]
    rows = [{"entity_id": str(index), "value": value} for index, value in enumerate(values)]
    write_csv(path, rows)
    assert list(read_csv(path, ("entity_id", "value"))) == rows


def test_pandas_reads_across_batches(tmp_path):
    path = tmp_path / "batches.csv"
    rows = [{"entity_id": f"{index:05}", "value": "N/A"} for index in range(1005)]
    write_csv(path, rows)
    assert list(read_csv(path)) == rows


@pytest.mark.parametrize("content,error", [
    ("", "headers"),
    ("entity_id,entity_id\na,b\n", "headers"),
    ("other,value\na,b\n", "headers"),
    ("entity_id,value\na\n", "columns"),
    ("entity_id,value\na,b,c\n", "columns"),
])
def test_pandas_rejects_invalid_csv(tmp_path, content, error):
    path = tmp_path / "invalid.csv"
    path.write_text(content, encoding="utf-8-sig")
    with pytest.raises(ValueError, match=error):
        list(read_csv(path, ("entity_id",)))


def test_pandas_accepts_header_only(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("entity_id,value\n", encoding="utf-8-sig")
    assert list(read_csv(path, ("entity_id",))) == []


def test_pandas_skips_blank_lines(tmp_path):
    path = tmp_path / "blank.csv"
    path.write_text("entity_id,value\na,N/A\n\nb,\n", encoding="utf-8-sig")
    assert list(read_csv(path)) == [{"entity_id": "a", "value": "N/A"},
                                   {"entity_id": "b", "value": ""}]
