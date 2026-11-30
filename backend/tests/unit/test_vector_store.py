from copy import deepcopy
from uuid import UUID

import pytest
from qdrant_client import QdrantClient

from app.config import settings
from app.rag import retriever
from app.storage.qdrant.collections import VectorStoreError, ensure_collection
from app.storage.qdrant.vector_store import pending_chunks, point_id, search_vectors, upsert_vectors


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings, "embedding_dimensions", 3)
    monkeypatch.setattr(settings, "qdrant_collection", "test_vectors")
    value = QdrantClient(":memory:")
    try:
        ensure_collection(value, create=True)
        yield value
    finally:
        value.close()


@pytest.fixture
def rows():
    return [dict(chunk_id="a" * 64, table_name="npcs", entity_id="fire-keeper", section="lore",
                 source_url="https://example.com/fire-keeper", text="The Fire Keeper tends the bonfire.",
                 metadata={"entity_name": "Fire Keeper"}),
            dict(chunk_id="b" * 64, table_name="weapons", entity_id="sword", section="description",
                 source_url="https://example.com/sword", text="A steel sword.", metadata={"entity_name": "Sword"})]


def test_stable_uuid_and_upsert_skip_unchanged_chunks(client, rows):
    assert str(UUID(point_id(rows[0]["chunk_id"]))) == point_id(rows[0]["chunk_id"])
    assert point_id(rows[0]["chunk_id"]) != point_id(rows[1]["chunk_id"])
    assert pending_chunks(client, rows) == rows
    upsert_vectors(client, rows, [[1, 0, 0], [0, 1, 0]])
    upsert_vectors(client, rows, [[1, 0, 0], [0, 1, 0]])
    assert client.count(settings.qdrant_collection).count == 2
    assert pending_chunks(client, rows) == []
    changed = deepcopy(rows)
    changed[0]["text"] = "Changed source text"
    assert pending_chunks(client, changed) == [changed[0]]


def test_collection_rejects_different_model_without_deleting(client, monkeypatch):
    monkeypatch.setattr(settings, "embedding_revision", "different")
    with pytest.raises(VectorStoreError, match="different embedding"):
        ensure_collection(client, create=True)
    assert client.collection_exists(settings.qdrant_collection)


def test_missing_collection_is_not_created_by_search(client, monkeypatch):
    monkeypatch.setattr(settings, "qdrant_collection", "not_indexed")
    with pytest.raises(VectorStoreError, match="missing"):
        ensure_collection(client)
    assert not client.collection_exists(settings.qdrant_collection)


def test_search_filters_category(client, rows):
    upsert_vectors(client, rows, [[1, 0, 0], [0, 1, 0]])
    hits = search_vectors(client, [1, 0, 0], 5, "weapons")
    assert [hit.payload["chunk_id"] for hit in hits] == [rows[1]["chunk_id"]]


def test_search_excludes_tables_before_limit(client, rows):
    # Vector [0, 1, 0] gần bản weapons nhất, nhưng bảng bị loại nên chỉ còn bản npcs.
    upsert_vectors(client, rows, [[1, 0, 0], [0, 1, 0]])
    hits = search_vectors(client, [0, 1, 0], 1, exclude_tables=("weapons",))
    assert [hit.payload["chunk_id"] for hit in hits] == [rows[0]["chunk_id"]]


def test_retriever_skips_upgrade_tables_unless_asked(client, monkeypatch):
    calls = []
    monkeypatch.setattr(retriever, "encode", lambda *args, **kwargs: [[1, 0, 0]])
    monkeypatch.setattr(retriever, "search_vectors", lambda *args: calls.append(args[4]) or [])
    retriever.semantic_items(None, client, "halberd", 5, None)
    retriever.semantic_items(None, client, "halberd", 5, "weapons_upgrades")
    assert calls == [retriever.UPGRADE_TABLES, ()]


def test_retriever_returns_current_text_and_skips_stale_vectors(client, rows, monkeypatch):
    upsert_vectors(client, rows, [[1, 0, 0], [0, 1, 0]])
    monkeypatch.setattr(retriever, "encode", lambda *args, **kwargs: [[1, 0, 0]])
    current = deepcopy(rows)
    current[1]["text"] = "Updated text requiring new embedding"
    monkeypatch.setattr(retriever, "get_chunks_by_ids", lambda *args: {row["chunk_id"]: row for row in current})
    result = retriever.retrieve(None, client, "Who tends the bonfire?")
    assert len(result["items"]) == 1
    assert result["items"][0]["entity_name"] == "Fire Keeper"
    assert result["items"][0]["source_url"] == rows[0]["source_url"]
    assert result["items"][0]["score"] > 0.99


def test_vector_count_must_match_rows(client, rows):
    with pytest.raises(ValueError, match="exactly one"):
        upsert_vectors(client, rows, [[1, 0, 0]])
    assert client.count(settings.qdrant_collection).count == 0

