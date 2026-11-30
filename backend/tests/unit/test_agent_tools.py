from unittest.mock import Mock

import pytest

from app.rag.agent import tools
from app.rag.agent.tools import EvidenceStore, ToolContext, run_tool


def chunk(chunk_id="a", text="physical_damage: 255", level="+10", infusion="Heavy"):
    return dict(chunk_id=chunk_id, table_name="weapons_upgrades", entity_id="claymore", section="upgrade",
                text=text, source_url="https://example.com/claymore", facts=None,
                metadata={"entity_name": "Claymore", "level": level, "infusion": infusion})


@pytest.fixture
def ctx(monkeypatch):
    # Tên đã đúng hoa thường; test riêng phần chuẩn hóa tên.
    monkeypatch.setattr(tools, "find_entity_tables", lambda connection, name, table=None: [])
    return ToolContext(connection=Mock())


def test_evidence_store_keeps_each_chunk_once_and_shortens_text():
    store = EvidenceStore()
    item = tools.format_item(chunk(text="x" * 1000))
    summaries = store.add([item, item])
    assert list(store.items) == ["a"]
    assert len(summaries[0]["text"]) == tools.SUMMARY_CHARS + 1  # Thêm dấu "…".
    assert summaries[0]["level"] == "+10"


def test_unknown_tool_and_bad_arguments_return_errors(ctx):
    assert "Unknown tool" in run_tool(ctx, "drop_table", {})["error"]
    assert "Invalid arguments" in run_tool(ctx, "list_variants", {"nam": "Claymore"})["error"]


def test_variant_stats_accepts_plain_level_and_stores_evidence(ctx, monkeypatch):
    named = Mock(return_value=[chunk()])
    monkeypatch.setattr(tools, "find_named_chunks", named)
    result = run_tool(ctx, "get_variant_stats", {"name": "Claymore", "level": "10", "infusion": "Heavy"})
    assert result["found"] and result["evidence"][0]["chunk_id"] == "a"
    assert named.call_args.args[5:] == ("+10", "Heavy")
    assert "a" in ctx.evidence.items


def test_missing_variant_warns_instead_of_substituting(ctx, monkeypatch):
    monkeypatch.setattr(tools, "find_named_chunks", lambda *args: [])
    result = run_tool(ctx, "get_variant_stats", {"name": "Claymore", "level": "+99", "infusion": "Heavy"})
    assert result["found"] is False and result["warning"]
    assert not ctx.evidence.items


def test_list_variants_groups_levels_by_infusion_in_numeric_order(ctx, monkeypatch):
    monkeypatch.setattr(tools, "get_upgrade_variants", lambda *args: [
        {"level": "+10", "infusion": "Heavy"}, {"level": "+2", "infusion": "Heavy"},
        {"level": "+0", "infusion": "Physical"}])
    assert run_tool(ctx, "list_variants", {"name": "Claymore"})["variants"] == {
        "Heavy": ["+2", "+10"], "Physical": ["+0"]}


@pytest.mark.parametrize("name,arguments,message", [
    ("get_variant_stats", {"name": "Claymore", "level": "ten", "infusion": "Heavy"}, "level"),
    ("get_entity_info", {"name": "Karla", "aspect": "gossip"}, "aspect"),
    ("find_teachers", {"topic": "cooking"}, "topic"),
    ("rank_variants", {"stat": "souls", "level": "+10", "infusion": "Heavy"}, "stat"),
    ("rank_variants", {"stat": "stability", "level": "+10", "infusion": "Heavy", "table": "rings"}, "table"),
    ("get_entity_info", {"name": "Karla", "limit": 50}, "limit"),
    ("search_text", {"query": "halberd Velka"}, "vector store"),
])
def test_invalid_values_are_reported_to_the_model(ctx, name, arguments, message):
    assert message in run_tool(ctx, name, arguments)["error"]


def test_resolve_entity_falls_back_from_exact_to_alias_to_similar(ctx, monkeypatch):
    monkeypatch.setattr(tools, "find_alias_candidates", lambda *args: [])
    monkeypatch.setattr(tools, "find_similar_name", lambda *args: "Claymore")
    tables = {"Claymore": [{"name": "Claymore", "table_name": "weapons"}]}
    monkeypatch.setattr(tools, "find_entity_tables", lambda connection, name, table=None: tables.get(name, []))
    result = run_tool(ctx, "resolve_entity", {"name": "Claymor"})
    assert result == {"how": "similar", "matches": [{"name": "Claymore", "table_name": "weapons"}]}


def test_tool_names_match_functions():
    assert set(tools.TOOLS) == {"resolve_entity", "get_entity_info", "list_variants", "get_variant_stats",
                                "find_teachers", "search_text", "rank_variants", "related_entities",
                                "find_mentions"}


def test_related_entities_returns_the_other_side_and_skips_same_name(ctx, monkeypatch):
    monkeypatch.setattr(tools, "find_related_entities", lambda *args: [
        {"relation": "requires_input", "from_name": "Moonlight Greatsword", "from_table": "soul_transposition",
         "to_name": "Soul of Consumed Oceiros", "to_table": "items"},
        {"relation": "produces", "from_name": "Moonlight Greatsword", "from_table": "soul_transposition",
         "to_name": "Moonlight Greatsword", "to_table": "weapons"}])
    result = run_tool(ctx, "related_entities", {"name": "moonlight greatsword"})
    assert result["related"] == [{"relation": "requires_input", "direction": "out",
                                  "name": "Soul of Consumed Oceiros", "table_name": "items"}]


def test_find_mentions_excludes_the_entity_itself(ctx, monkeypatch):
    own = dict(chunk(chunk_id="own"), metadata={"entity_name": "Soul of Consumed Oceiros"})
    boss = dict(chunk(chunk_id="boss"), metadata={"entity_name": "Oceiros, The Consumed King"})
    monkeypatch.setattr(tools, "find_phrase_chunks", lambda *args: [own, boss])
    result = run_tool(ctx, "find_mentions", {"name": "Soul of Consumed Oceiros"})
    assert [item["chunk_id"] for item in result["evidence"]] == ["boss"]
