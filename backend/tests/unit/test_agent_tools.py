from contextlib import nullcontext
import json
from unittest.mock import Mock

import pytest

from app.rag.agent import tools
from app.rag.agent.tools import TOOLS, Evidence, ToolContext, gemini_schema, run_tool

FACTS = {"name": "Claymore", "level": "+10", "infusion": "Heavy", "physical_damage": "255",
         "strength_scaling": "A", "source_url": "https://example.com/claymore"}


def row(chunk_id="a", text="physical_damage: 255", level="+10", infusion="Heavy", facts=FACTS):
    return dict(chunk_id=chunk_id, table_name="weapons_upgrades", entity_id="claymore", section="upgrade",
                text=text, source_url="https://example.com/claymore", facts=facts,
                metadata={"entity_name": "Claymore", "level": level, "infusion": infusion})


@pytest.fixture
def ctx():
    connection = Mock()
    connection.begin_nested.return_value = nullcontext()
    return ToolContext(connection=connection)


def test_declarations_are_plain_openapi_without_refs_titles_or_nulls():
    text = json.dumps([tool.declaration() for tool in TOOLS])
    assert "$ref" not in text and "$defs" not in text and '"title"' not in text
    assert "additionalProperties" not in text and '"null"' not in text
    final = next(tool for tool in TOOLS if tool.name == "final_answer").declaration()["parameters"]
    assert final["properties"]["citations"]["items"]["required"] == ["chunk_id", "quote"]
    assert gemini_schema(tools.GetVariantParams)["properties"]["level"]["nullable"] is True


def test_evidence_keeps_chunk_once_shortens_text_and_exposes_stat_id():
    evidence = Evidence()
    item = tools.format_item(row(text="x" * 1000))
    summaries = evidence.add([item, item], with_stats=True)
    assert list(evidence.items) == ["a"]
    assert len(summaries[0]["text"]) == tools.TEXT_CHARS + 1  # Thêm dấu "…".
    assert summaries[0]["stat_id"] == "weapons_upgrades:claymore"
    assert summaries[0]["stats"]["Physical"] == "255"
    assert "stats" not in evidence.add([item])[0]  # Mặc định không gửi cả bảng chỉ số cho model.


def test_unknown_tool_bad_arguments_and_final_answer_are_rejected(ctx):
    assert "Unknown tool" in run_tool(ctx, "drop_table", {})["error"]
    assert "Unknown tool" in run_tool(ctx, "final_answer", {})["error"]  # Vòng lặp tự xử lý final_answer.
    error = run_tool(ctx, "search", {"query": "x", "sql": "drop"})["error"]
    assert "query" in error and "sql" in error


def test_tool_failure_is_reported_to_the_agent_not_raised(ctx, monkeypatch):
    monkeypatch.setattr(tools, "search_entity_names", Mock(side_effect=RuntimeError("db down")))
    assert "find_entity failed" in run_tool(ctx, "find_entity", {"name": "Claymore"})["error"]


def test_get_variant_normalizes_level_and_lists_real_levels(ctx, monkeypatch):
    monkeypatch.setattr(tools, "get_upgrade_variants", lambda connection, names: [
        {"level": "+0", "infusion": "Heavy"}, {"level": "+10", "infusion": "Heavy"}, {"level": "+2", "infusion": "Heavy"}])
    variants = Mock(return_value=[row()])
    monkeypatch.setattr(tools, "find_variant_chunks", variants)
    result = run_tool(ctx, "get_variant", {"name": "Claymore", "level": "10", "infusion": "Heavy"})
    assert variants.call_args.args[1:4] == ("Claymore", "+10", "Heavy")
    assert result["available_levels"] == {"Heavy": "+0..+10"}
    assert result["evidence"][0]["stats"]["Physical"] == "255"
    assert "weapons_upgrades:claymore" in ctx.evidence.stats


def test_get_variant_never_substitutes_a_missing_level(ctx, monkeypatch):
    monkeypatch.setattr(tools, "get_upgrade_variants", lambda connection, names: [{"level": "+10", "infusion": "Heavy"}])
    monkeypatch.setattr(tools, "find_variant_chunks", Mock(return_value=[]))
    result = run_tool(ctx, "get_variant", {"name": "Claymore", "level": "+99"})
    assert result["found"] is False and result["evidence"] == [] and result["available_levels"]


def test_rank_only_accepts_declared_stat_keys(ctx, monkeypatch):
    ranked = Mock(return_value=[row()])
    monkeypatch.setattr(tools, "rank_upgrade_facts", ranked)
    assert "stat must be one of" in run_tool(ctx, "rank", {"stat": "name; drop", "level": "+10",
                                                            "infusion": "Heavy"})["error"]
    result = run_tool(ctx, "rank", {"stat": "physical_damage", "level": "10", "infusion": "Heavy"})
    assert result["found"] and ranked.call_args.args[1:5] == ("weapons_upgrades", "physical_damage", "+10", "Heavy")


def test_search_fuses_keyword_and_vector_and_skips_upgrades_by_default(ctx, monkeypatch):
    keyword = Mock(return_value=[{**row("k", level="", facts=None), "rank": 0.5}])
    vector = Mock(return_value=[tools.format_item(row("v", level="", facts=None), 0.9, "semantic")])
    monkeypatch.setattr(tools, "search_chunks_text", keyword)
    monkeypatch.setattr(tools, "_vector_items", vector)
    result = run_tool(ctx, "search", {"query": "halberd Velka", "limit": 2})
    assert {item["chunk_id"] for item in result["evidence"]} == {"k", "v"}
    assert keyword.call_args.args[4] == tools.UPGRADE_TABLES  # exclude_tables
    run_tool(ctx, "search", {"query": "Claymore Heavy", "mode": "keyword", "include_upgrades": True})
    assert keyword.call_args.args[4] == () and vector.call_count == 1  # keyword: không gọi vector


def test_related_returns_the_other_side_and_skips_copies(ctx, monkeypatch):
    relations = Mock(return_value=[{"relation": "requires_input", "from_name": "Moonlight Greatsword",
                                    "from_table": "weapons", "to_name": "Soul of Consumed Oceiros",
                                    "to_table": "items"}])
    monkeypatch.setattr(tools, "find_related_entities", relations)
    result = run_tool(ctx, "related", {"name": "Moonlight Greatsword"})
    assert result["related"] == [{"relation": "requires_input", "direction": "out",
                                  "name": "Soul of Consumed Oceiros", "table": "items"}]
    assert relations.call_args.args[3] == tools.COPY_RELATIONS


def test_catalog_lists_tables_sections_and_rank_stats():
    text = tools.catalog(["npcs", "weapons"], ["location", "lore"])
    assert "npcs, weapons" in text and "location, lore" in text and "physical_damage" in text


def test_get_variant_without_level_returns_lowest_and_highest_per_infusion(ctx, monkeypatch):
    monkeypatch.setattr(tools, "get_upgrade_variants", lambda connection, names: [{"level": "+0", "infusion": "Heavy"}])
    rows = [row(f"h{level}", level=f"+{level}") for level in range(11)] + [row("s0", level="+0", infusion="Sharp")]
    monkeypatch.setattr(tools, "find_variant_chunks", Mock(return_value=rows))
    result = run_tool(ctx, "get_variant", {"name": "Claymore", "infusion": None})
    assert [item["chunk_id"] for item in result["evidence"]] == ["h0", "h10", "s0"]
