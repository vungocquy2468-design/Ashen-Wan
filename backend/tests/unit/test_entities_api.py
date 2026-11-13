from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.main import app
from app.api import dependencies


@pytest.mark.parametrize("query", ["", "name=", "name=%20%20", "name=test&limit=0", "name=test&limit=101", "name=test&offset=-1"])
def test_invalid_search_parameters(query):
    def no_database():
        yield None
    app.dependency_overrides[dependencies.get_connection] = no_database
    try:
        with TestClient(app) as client:
            assert client.get("/api/entities?" + query).status_code == 422
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("query", ["chunks_limit=101", "relations_offset=-1", "relations_limit=0"])
def test_invalid_detail_parameters(query):
    def no_database():
        yield None
    app.dependency_overrides[dependencies.get_connection] = no_database
    try:
        with TestClient(app) as client:
            assert client.get("/api/entities/npcs/test?" + query).status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_database_failure_returns_safe_503(monkeypatch):
    failure = OperationalError("connect", {}, Exception("private connection details"))
    monkeypatch.setattr(dependencies.engine, "connect", Mock(side_effect=failure))
    with TestClient(app) as client:
        response = client.get("/api/entities", params={"name": "test"})
        assert response.status_code == 503
        assert response.json() == {"detail": "PostgreSQL unavailable"}
        assert client.get("/api/health").status_code == 200
