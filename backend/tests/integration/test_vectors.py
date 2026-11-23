import os
from uuid import uuid4

import pytest

from app.config import settings
from app.ingest import indexer
from app.storage.qdrant.client import get_client

pytestmark = pytest.mark.skipif(os.getenv("TEST_QDRANT") != "1", reason="Set TEST_QDRANT=1 with PostgreSQL and Qdrant running")


def test_indexing_twice_skips_existing_vectors(monkeypatch):
    monkeypatch.setattr(settings, "qdrant_collection", "ashen_test_" + uuid4().hex)
    monkeypatch.setattr(settings, "embedding_dimensions", 3)
    encode = lambda texts, **kwargs: [[1.0, 0.0, 0.0] for _ in texts]
    monkeypatch.setattr(indexer, "encode", encode)
    client = get_client()
    try:
        first = indexer.index_vectors(limit=2)
        assert first["indexed"] == first["vector_count"] == 2
        assert first["complete"] is False
        second = indexer.index_vectors(limit=2)
        assert second["indexed"] == 0
        assert second["skipped"] == second["vector_count"] == 2
    finally:
        if client.collection_exists(settings.qdrant_collection):
            client.delete_collection(settings.qdrant_collection)
