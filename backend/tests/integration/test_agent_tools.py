"""Công cụ của agent trên PostgreSQL thật (không gọi Gemini, không cần Qdrant: search dùng mode=keyword)."""
import os

import pytest
from sqlalchemy import text

from app.rag.agent.tools import ToolContext, run_tool
from app.storage.postgres.connection import get_engine
from app.storage.postgres.repositories import list_entity_tables, list_section_groups

pytestmark = pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Set TEST_POSTGRES=1")


@pytest.fixture
def ctx():
    engine = get_engine()
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            yield ToolContext(connection=connection)
    finally:
        engine.dispose()


@pytest.mark.parametrize("name,expected,table", [
    ("Claymore", "Claymore", "weapons"),
    ("claymor", "Claymore", "weapons"),  # gõ sai
    ("Cornyx", "Cornyx of the Great Swamp", "npcs"),  # tên ngắn: NPC đứng đầu
    ("Andre", "Blacksmith Andre", "npcs"),
])
def test_find_entity_on_real_names(ctx, name, expected, table):
    first = run_tool(ctx, "find_entity", {"name": name})["matches"][0]
    assert (first["name"], first["table_name"]) == (expected, table)


def test_keyword_search_finds_rare_word_in_text(ctx):
    result = run_tool(ctx, "search", {"query": "halberd Velka", "mode": "keyword"})
    assert "Red Hilted Halberd" in {item["entity"] for item in result["evidence"]}
    assert all(item["table"] not in ("weapons_upgrades", "shields_upgrades") for item in result["evidence"])


def test_get_variant_exact_and_missing(ctx):
    result = run_tool(ctx, "get_variant", {"name": "Claymore", "level": "+10", "infusion": "Heavy"})
    assert result["found"] and result["evidence"][0]["stats"]["Physical"] == "255"
    assert result["available_levels"]["Heavy"] == "+0..+10"
    missing = run_tool(ctx, "get_variant", {"name": "Claymore", "level": "+99"})
    assert missing["found"] is False and missing["evidence"] == []


def test_get_entity_reads_one_section_group(ctx):
    result = run_tool(ctx, "get_entity", {"name": "Karla", "sections": ["location"]})
    assert result["found"] and {item["section"] for item in result["evidence"]} == {"location"}
    assert "Irithyll Dungeon" in result["evidence"][0]["text"]


def test_rank_and_related(ctx):
    ranked = run_tool(ctx, "rank", {"stat": "physical_damage", "level": "+10", "infusion": "Heavy"})
    assert ranked["evidence"][0]["entity"] == "Great Mace" and ranked["evidence"][0]["stats"]["Physical"] == "320"
    related = run_tool(ctx, "related", {"name": "Moonlight Greatsword"})
    assert "Soul of Consumed Oceiros" in {item["name"] for item in related["related"]}


def test_catalog_comes_from_the_database(ctx):
    assert "npcs" in list_entity_tables(ctx.connection)
    sections = list_section_groups(ctx.connection)
    assert {"location", "lore", "dialogue"} <= set(sections) and "dialogue > When first met" not in sections


def test_keyword_search_prefers_the_exact_phrase(ctx):
    result = run_tool(ctx, "search", {"query": "Coiled Sword", "mode": "keyword"})
    assert all("coiled sword" in item["text"].lower() for item in result["evidence"])
