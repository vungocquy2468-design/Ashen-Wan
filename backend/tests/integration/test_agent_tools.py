"""Công cụ agent trên PostgreSQL thật, không gọi model; search dùng mode=keyword, không cần Qdrant."""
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
    result = run_tool(ctx, "find_entity", {"name": name})
    first = result["matches"][0]
    assert (first["name"], first["table_name"]) == (expected, table)
    assert result["evidence"] and any(item["entity"] == expected and item["table"] == table
                                      for item in result["evidence"])
    assert all(item["chunk_id"] in ctx.evidence.items for item in result["evidence"])


def test_base_requirements_are_available_without_another_tool_call(ctx):
    result = run_tool(ctx, "get_entity", {"name": "Uchigatana", "table": "weapons"})
    stats = next(item["stats"] for item in result["evidence"] if "stats" in item)
    assert stats["STR req"] == "11" and stats["DEX req"] == "16"


def test_keyword_search_finds_rare_word_in_text(ctx):
    result = run_tool(ctx, "search", {"query": "halberd Velka", "mode": "keyword"})
    assert "Red Hilted Halberd" in {item["entity"] for item in result["evidence"]}
    assert all(item["table"] not in ("weapons_upgrades", "shields_upgrades") for item in result["evidence"])


def test_get_variant_exact_and_missing(ctx):
    result = run_tool(ctx, "get_variant", {"name": "Claymore", "level": "+10", "infusion": "Heavy"})
    assert result["found"] and result["evidence"][0]["stats"]["Physical"] == "255"
    assert result["available_levels"]["Heavy"] == "+0..+10"
    for level in ("+99", "+100"):
        missing = run_tool(ctx, "get_variant", {"name": "Claymore", "level": level, "infusion": "Heavy"})
        assert missing["found"] is False and missing["evidence"] == []
        assert "status=insufficient" in missing["hint"]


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


def test_search_reads_location_in_the_same_call(ctx):
    result = run_tool(ctx, "search", {"query": "Cornyx pyromancy", "mode": "keyword", "table": "npcs",
                                      "limit": 1, "read_sections": ["location"]})
    locations = [item for item in result["evidence"] if item["section"] == "location"]
    assert locations and any("Undead Settlement" in item["text"] for item in locations)
    assert all(item["chunk_id"] in ctx.evidence.items for item in result["evidence"])


def test_get_entity_resolves_a_boss_alias_and_returns_its_location(ctx):
    result = run_tool(ctx, "get_entity", {"name": "Consumed Oceiros", "table": "bosses",
                                         "sections": ["location"]})
    assert result["found"] is True
    assert result["matches"][0]["name"] == "Oceiros, The Consumed King"
    assert all(item["entity"] == "Oceiros, The Consumed King" for item in result["evidence"])
    assert "Consumed King's Garden" in result["evidence"][0]["text"]


def test_missing_section_keeps_the_starting_entity_and_exposes_its_origin(ctx):
    result = run_tool(ctx, "get_entity", {"name": "Moonlight Greatsword",
                                         "sections": ["location", "general_information"]})
    assert result["found"] is True
    assert result["requested_sections_missing"] == ["location", "general_information"]
    assert all(item["entity"] == "Moonlight Greatsword" for item in result["evidence"])
    assert any("Soul of Consumed Oceiros" in item["text"] for item in result["evidence"])


def test_multiple_sections_get_evidence_before_dialogue_uses_the_entire_limit(ctx):
    result = run_tool(ctx, "get_entity", {"name": "Yoel of Londor", "table": "npcs",
                                         "sections": ["dialogue", "facts"], "limit": 2})
    assert result["found"] and len(result["evidence"]) == 2
    assert [item["section"].split(" > ")[0] for item in result["evidence"]] == ["dialogue", "facts"]
    assert all(item["entity"] == "Yoel of Londor" for item in result["evidence"])
    assert all(item["chunk_id"] in ctx.evidence.items and item["source_text"] for item in result["evidence"])


def test_section_priority_respects_the_callers_order_and_skips_nonexistent_groups(ctx):
    result = run_tool(ctx, "get_entity", {"name": "Yoel of Londor", "table": "npcs",
        "sections": ["not_a_real_section", "facts", "dialogue", "facts"], "limit": 2})
    assert len(result["evidence"]) == 2
    assert [item["section"].split(" > ")[0] for item in result["evidence"]] == ["facts", "dialogue"]
    assert "not_a_real_section" not in {item["section"] for item in result["evidence"]}


def test_balanced_sections_keep_original_chunk_order_inside_each_group(ctx):
    single = run_tool(ctx, "get_entity", {"name": "Yoel of Londor", "table": "npcs",
                                         "sections": ["dialogue"], "limit": 4})
    mixed = run_tool(ctx, "get_entity", {"name": "Yoel of Londor", "table": "npcs",
                                        "sections": ["dialogue", "facts"], "limit": 4})
    dialogue = [item["chunk_id"] for item in mixed["evidence"] if item["section"].split(" > ")[0] == "dialogue"]
    assert dialogue == [item["chunk_id"] for item in single["evidence"]][:len(dialogue)]
    assert len(mixed["evidence"]) == 4 and any(item["section"] == "facts" for item in mixed["evidence"])


def test_get_entity_without_sections_reads_every_table_before_a_second_chunk(ctx):
    # bosses có 11 section; trước đây limit 5 chỉ lấy bosses nên mất bosses_stats (souls/HP).
    result = run_tool(ctx, "get_entity", {"name": "Pontiff Sulyvahn"})
    tables = [item["table"] for item in result["evidence"]]
    assert len(tables) == 5 and tables[:2] == ["bosses", "bosses_stats"]
    assert any("souls: 28,000" in item["text"] for item in result["evidence"])


def test_stats_rows_start_from_the_first_ng_cycle(ctx):
    result = run_tool(ctx, "get_entity", {"name": "Pontiff Sulyvahn", "sections": ["stats"], "limit": 2})
    assert all("| ng: 0 |" in item["text"] for item in result["evidence"])
    assert {item["text"].split("| variant: ")[1].split(" |")[0] for item in result["evidence"]} == {"Clone", "Main"}


def test_a_limit_smaller_than_section_count_is_still_respected(ctx):
    result = run_tool(ctx, "get_entity", {"name": "Yoel of Londor", "table": "npcs",
                                         "sections": ["facts", "dialogue"], "limit": 1})
    assert len(result["evidence"]) == 1 and result["evidence"][0]["section"] == "facts"
