from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_connection
from app.api.routes import search
from app.main import app
from app.rag.embeddings import EmbeddingError
from app.storage.qdrant.client import get_client
from app.storage.qdrant.collections import VectorStoreError


@pytest.fixture
def client():
    app.dependency_overrides[get_connection] = lambda: None
    app.dependency_overrides[get_client] = lambda: None
    try:
        with TestClient(app) as value:
            yield value
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("query", ["", "query=", "query=%20%20", "query=test&limit=0",
                                   "query=test&limit=21", "query=test&table_name="])
def test_search_validates_input(client, query):
    assert client.get("/api/search?" + query).status_code == 422


def test_search_passes_trimmed_query_and_filter(client, monkeypatch):
    retrieve = Mock(return_value={"items": [], "limit": 3})
    monkeypatch.setattr(search, "retrieve", retrieve)
    response = client.get("/api/search", params={"query": "  Fire Keeper  ", "limit": 3, "table_name": "npcs"})
    assert response.status_code == 200
    retrieve.assert_called_once_with(None, None, "Fire Keeper", 3, "npcs")


@pytest.mark.parametrize("error", [EmbeddingError("private file path"), VectorStoreError("private config"),
                                  httpx.ConnectError("private network")])
def test_search_failure_is_safe_503(client, monkeypatch, error):
    monkeypatch.setattr(search, "retrieve", Mock(side_effect=error))
    response = client.get("/api/search", params={"query": "Fire Keeper"})
    assert response.status_code == 503
    assert "private" not in response.text

