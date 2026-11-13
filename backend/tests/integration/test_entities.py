import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.api.dependencies import engine
from app.storage.postgres.models import entities

pytestmark = pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Set TEST_POSTGRES=1")


@pytest.fixture
def client():
    with TestClient(app) as value:
        yield value


def find_sword(client, table_name="weapons"):
    response = client.get("/api/entities", params={"name": "Anri's Straight Sword", "table_name": table_name, "limit": 1})
    assert response.status_code == 200
    return response.json()["items"][0]


def test_search_ignores_case_and_supports_pagination(client):
    params = {"name": "  SWORD  ", "table_name": "weapons", "limit": 2}
    first = client.get("/api/entities", params=params).json()
    second = client.get("/api/entities", params={**params, "offset": 2}).json()
    assert first["total"] == second["total"] > 2
    assert len(first["items"]) == len(second["items"]) == 2
    assert {r["entity_id"] for r in first["items"]}.isdisjoint(r["entity_id"] for r in second["items"])
    assert client.get("/api/entities", params=params).json() == first
    assert all("sword" in r["name"].lower() and r["table_name"] == "weapons" for r in first["items"])
    beyond = client.get("/api/entities", params={**params, "offset": 999999}).json()
    assert beyond["items"] == [] and beyond["total"] == first["total"]


@pytest.mark.parametrize("name", ["%", "_", "' OR 1=1 --"])
def test_search_treats_special_characters_as_text(client, name):
    with engine.connect() as connection:
        names = connection.execute(select(entities.c.name)).scalars().all()
    response = client.get("/api/entities", params={"name": name})
    assert response.status_code == 200
    assert response.json()["total"] == sum(name.lower() in value.lower() for value in names)


def test_detail_scopes_facts_chunks_and_both_relation_directions(client):
    item = find_sword(client)
    path = f"/api/entities/{item['table_name']}/{item['entity_id']}"
    response = client.get(path, params={"chunks_limit": 1, "relations_limit": 1})
    assert response.status_code == 200
    result = response.json()
    assert result["facts"]["name"] == item["name"]
    assert result["chunks"]["total"] == result["entity"]["chunk_count"] > 1
    assert len(result["chunks"]["items"]) == 1
    assert result["chunks"]["items"][0]["entity_id"] == item["entity_id"]
    assert result["chunks"]["items"][0]["source_url"]
    assert result["relations"]["total"] > 1
    edge = result["relations"]["items"][0]
    assert edge["from_name"] and edge["to_name"]
    key = (item["table_name"], item["entity_id"])
    assert key in [(edge["from_table"], edge["from_entity_id"]), (edge["to_table"], edge["to_entity_id"])]
    next_page = client.get(path, params={"chunks_limit": 1, "chunks_offset": 1, "relations_limit": 1, "relations_offset": 1}).json()
    assert next_page["chunks"]["items"][0]["chunk_id"] != result["chunks"]["items"][0]["chunk_id"]
    assert next_page["relations"]["items"][0]["relation_id"] != edge["relation_id"]
    all_chunks = client.get(path, params={"chunks_limit": 100}).json()["chunks"]["items"]
    positions = [tuple(int(r["metadata"].get(k) or 0) for k in ("unit_index", "unit_part", "chunk_index")) for r in all_chunks]
    assert positions == sorted(positions)


def test_upgrade_detail_preserves_level_and_parent(client):
    item = find_sword(client, "weapons_upgrades")
    result = client.get(f"/api/entities/{item['table_name']}/{item['entity_id']}").json()
    assert isinstance(result["facts"]["level"], str)
    assert result["entity"]["parent_table"] == "weapons"
    assert result["entity"]["parent_entity_id"]


def test_unknown_records(client):
    assert client.get("/api/entities", params={"name": "__ashen_no_such_entity__"}).json()["items"] == []
    assert client.get("/api/entities/npcs/nonexistent-id").status_code == 404
    item = find_sword(client)
    assert client.get(f"/api/entities/nonexistent-table/{item['entity_id']}").status_code == 404
