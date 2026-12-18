from contextlib import nullcontext
import json
from unittest.mock import Mock

import pytest

from app.rag.agent import tools
from app.rag.agent.tools import TOOLS, Evidence, ToolContext, run_tool

FACTS = {"name": "Claymore", "level": "+10", "infusion": "Heavy", "physical_damage": "255",
         "strength_scaling": "A", "source_url": "https://example.com/claymore"}


def row(chunk_id="a", text="physical_damage: 255", level="+10", infusion="Heavy", facts=FACTS):
    return dict(chunk_id=chunk_id, table_name="weapons_upgrades", entity_id="claymore", section="upgrade",
                text=text, source_url="https://example.com/claymore", facts=facts,
                metadata={"entity_name": "Claymore", "level": level, "infusion": infusion})


@pytest.fixture
def ctx(monkeypatch):
    monkeypatch.setattr(tools, "evidence_tables", lambda _: (("items", "npcs", "spells"), {"miracles": "spells"}))
    monkeypatch.setattr(tools, "list_section_groups", lambda _: ["facts", "effect"])
    connection = Mock()
    connection.begin_nested.return_value = nullcontext()
    return ToolContext(connection=connection)


def test_declarations_keep_refs_and_nullable_fields_in_strict_json_schema():
    declarations = [tool.declaration() for tool in TOOLS]
    assert all(item["strict"] for item in declarations)
    final = next(tool for tool in TOOLS if tool.name == "final_answer").declaration()["parameters"]
    assert final["$defs"]["Citation"]["required"] == ["chunk_id", "quote", "text_vi"]
    assert "source_translations" not in final["properties"]
    assert final["$defs"]["Citation"]["properties"]["text_vi"]["minLength"] == 1
    level = next(tool for tool in TOOLS if tool.name == "get_variant").declaration()["parameters"]["properties"]["level"]
    assert {"type": "null"} in level["anyOf"]
    assert '"default":' not in json.dumps(declarations)


def test_evidence_keeps_chunk_once_shortens_text_and_exposes_stat_id():
    evidence = Evidence()
    item = tools.format_item(row(text="x" * 1000))
    summaries = evidence.add([item, item], with_stats=True)
    assert list(evidence.items) == ["a"]
    assert len(summaries[0]["text"]) == tools.TEXT_CHARS + 1  # Thêm dấu "…".
    assert summaries[0]["source_text"] == item["text"]
    assert "source_text" not in summaries[1]
    assert "source_text" not in evidence.add([item])[0]
    assert summaries[0]["stat_id"] == "weapons_upgrades:claymore"
    assert summaries[0]["stats"]["Physical"] == "255"
    assert "stats" not in evidence.add([item])[0]  # Mặc định không gửi cả bảng chỉ số cho model.


def test_full_source_for_translation_uses_the_same_display_limit():
    item = tools.format_item(row(text="x" * 9000))
    summary = Evidence().add([item])[0]
    assert summary["source_text"] == item["text"][:8000]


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


@pytest.mark.parametrize("matches", [
    [("Long Sword", "weapons", 0.86), ("Short Sword", "weapons", 0.85)],
    [("Long Sword", "weapons", 0.61)],
    [("Sword", "items", 2.0), ("Long Sword", "weapons", 1.0)],
    [],
])
def test_variant_keeps_uncertain_or_nonweapon_matches_out_of_evidence(ctx, monkeypatch, matches):
    names = [{"name": name, "table_name": table, "score": score} for name, table, score in matches]
    monkeypatch.setattr(tools, "search_entity_names", lambda *_: names)
    variants = Mock(return_value=[])
    monkeypatch.setattr(tools, "get_upgrade_variants", variants)
    result = run_tool(ctx, "get_variant", {"name": "Sword", "level": "+10", "infusion": "Raw"})
    assert not result["found"] and result["matches"] == names and not result["evidence"]
    assert not ctx.evidence.items and variants.call_count == 1


def test_hybrid_complements_only_within_limit_and_table(ctx, monkeypatch):
    def passage(key, section, name):
        return {**row(key, level="", facts=None), "table_name": "items", "section": section,
                "metadata": {"entity_name": name}, "rank": 1}

    rows = [passage("first", "notes", "Black Knight Sword"), passage("second", "lore", "Other"),
            passage("third", "lore", "Other"), passage("fourth", "location", "Another")]
    monkeypatch.setattr(tools, "search_chunks_text", lambda *_: rows)
    monkeypatch.setattr(tools, "_vector_items", lambda *_: [])
    monkeypatch.setattr(tools, "find_query_names", lambda *_: ["Knight", "Black Knight Sword"])
    monkeypatch.setattr(tools, "localized_rows", lambda *_: [])
    read = Mock(return_value=[passage("extra", "effect", "Black Knight Sword")])
    monkeypatch.setattr(tools, "find_search_overviews", read)
    ctx.table_name = "items"
    result = run_tool(ctx, "search", {"query": "black knight sword", "limit": 4})
    assert read.call_args.args[1:] == (["Black Knight Sword"], tools.SECTIONS, "items")
    assert [item["chunk_id"] for item in result["evidence"]] == ["first", "second", "extra", "fourth"]
    assert set(ctx.evidence.items) == {"first", "second", "extra", "fourth"}
    for args in ({"mode": "keyword"}, {"include_upgrades": True}, {"limit": 2}):
        run_tool(ctx, "search", {"query": "black knight sword", **args})
    assert read.call_count == 1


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


def test_catalog_scopes_table_enums_to_searchable_tables_without_mutating_rank(ctx):
    catalog = tools.tool_catalog(ctx.connection)
    assert tools.tool_catalog(ctx.connection) is catalog
    assert "miracles" not in catalog.prompt
    fields = {item["name"]: item["parameters"]["properties"] for item in catalog.declarations}
    for name in ("get_entity", "find_entity", "search"):
        assert fields[name]["table"]["anyOf"] == [
            {"type": "string", "enum": ["items", "npcs", "spells"]}, {"type": "null"}]
    assert fields["rank"]["table"]["enum"] == ["weapons_upgrades", "shields_upgrades"]


def test_unknown_filter_does_not_silently_widen_the_query(ctx, monkeypatch):
    read = Mock()
    monkeypatch.setattr(tools, "search_chunks_text", read)
    result = run_tool(ctx, "search", {"query": "test", "table": "invented", "mode": "keyword"})
    assert "Unknown table" in result["error"]
    read.assert_not_called()


def test_short_quote_hint_is_verbatim_and_sent_once():
    item = tools.format_item(row("effect-123", text="Entity: Ring | Content: Restores 10 HP."))
    first, second = Evidence().add([item, item])
    assert first["quote_hint"] == "Restores 10 HP."
    assert "quote_hint" not in second


def test_long_source_offers_a_verbatim_short_sentence_and_stable_alias():
    text = "Entity: Ring | Content: Restores 10 HP. " + "More details. " * 12
    item = tools.format_item(row("a" * 64, text=text))
    evidence = Evidence()
    first = {"evidence": evidence.add([item])}
    evidence.shorten_ids(first)
    second = {"evidence": evidence.add([tools.format_item(row("b" * 64, text=text)), item])}
    evidence.shorten_ids(second)
    assert first["evidence"][0]["quote_hint"] == "Restores 10 HP."
    assert [i["chunk_id"] for i in second["evidence"]] == ["source-2", "source-1"]
    assert first["evidence"][0]["chunk_id"] == "source-1"
    assert evidence.aliases["source-1"] == item["chunk_id"] == "a" * 64
    assert Evidence().aliases == {}


def test_get_variant_without_level_returns_lowest_and_highest_per_infusion(ctx, monkeypatch):
    monkeypatch.setattr(tools, "get_upgrade_variants", lambda connection, names: [{"level": "+0", "infusion": "Heavy"}])
    rows = [row(f"h{level}", level=f"+{level}") for level in range(11)] + [row("s0", level="+0", infusion="Sharp")]
    monkeypatch.setattr(tools, "find_variant_chunks", Mock(return_value=rows))
    result = run_tool(ctx, "get_variant", {"name": "Claymore", "infusion": None})
    assert [item["chunk_id"] for item in result["evidence"]] == ["h0", "h10", "s0"]


def test_find_entity_returns_evidence_without_discarding_alternative_matches(ctx, monkeypatch):
    matches = [{"name": "Claymore", "table_name": "weapons", "score": 0.9},
               {"name": "Other", "table_name": "weapons", "score": 0.6}]
    monkeypatch.setattr(tools, "search_entity_names", lambda *args: matches)
    reader = Mock(side_effect=lambda connection, name, table, sections, limit: [row(name)])
    monkeypatch.setattr(tools, "find_entity_chunks", reader)

    result = run_tool(ctx, "find_entity", {"name": "Claymor", "sections": ["location"], "limit": 2})

    assert result["matches"] == matches
    assert {item["chunk_id"] for item in result["evidence"]} == {"Claymore", "Other"}
    assert result["evidence"][0]["stats"]["Physical"] == "255"
    assert reader.call_count == 2 and "Claymore" in ctx.evidence.items


def test_find_entity_reads_at_most_three_candidates_and_prefers_exact_matches(ctx, monkeypatch):
    matches = [{"name": f"Candidate {index}", "table_name": "npcs", "score": 1.0} for index in range(5)]
    monkeypatch.setattr(tools, "search_entity_names", lambda *args: matches)
    reader = Mock(side_effect=lambda connection, name, *args: [row(name)])
    monkeypatch.setattr(tools, "find_entity_chunks", reader)
    result = run_tool(ctx, "find_entity", {"name": "Candidate"})
    assert len(result["evidence"]) == 3 and result["matches"] == matches
    assert reader.call_count == 3
    matches[0]["score"] = 2.0
    reader.reset_mock()
    result = run_tool(ctx, "find_entity", {"name": "Candidate 0"})
    assert len(result["evidence"]) == 1 and reader.call_count == 1


def test_find_entity_without_matches_does_not_read_another_entity(ctx, monkeypatch):
    monkeypatch.setattr(tools, "search_entity_names", lambda *args: [])
    reader = Mock()
    monkeypatch.setattr(tools, "find_entity_chunks", reader)
    result = run_tool(ctx, "find_entity", {"name": "Nobody"})
    assert result["matches"] == [] and result["evidence"] == []
    reader.assert_not_called()


def test_get_entity_exposes_stats_beyond_the_text_preview(ctx, monkeypatch):
    monkeypatch.setattr(tools, "find_entity_chunks", lambda *args: [row(text="x" * 1000)])
    result = run_tool(ctx, "get_entity", {"name": "Claymore"})
    assert len(result["evidence"][0]["text"]) == tools.TEXT_CHARS + 1
    assert result["evidence"][0]["stats"]["Physical"] == "255"


def test_stat_values_are_sent_once_per_entity_in_a_tool_result():
    evidence = Evidence()
    summaries = evidence.add([tools.format_item(row("first")), tools.format_item(row("second"))],
                             with_stats=True)
    assert summaries[0]["stats"]["Physical"] == "255"
    assert summaries[1]["stat_id"] == summaries[0]["stat_id"]
    assert "stats" not in summaries[1]


def test_search_can_read_requested_context_for_at_most_three_candidates(ctx, monkeypatch):
    primary = [{**row(str(index), facts=None), "table_name": "npcs", "rank": 1.0,
                "metadata": {"entity_name": f"Teacher {index}"}} for index in range(5)]
    monkeypatch.setattr(tools, "search_chunks_text", lambda *args: primary)

    def read(connection, name, table, sections, limit):
        assert table == "npcs" and sections == ("location",) and limit == 1
        return [{**row(f"location-{name}", facts=None), "table_name": "npcs", "section": "location",
                 "metadata": {"entity_name": name}}]

    monkeypatch.setattr(tools, "find_entity_chunks", read)
    result = run_tool(ctx, "search", {"query": "pyromancy teacher", "mode": "keyword", "limit": 8,
                                      "read_sections": ["location"]})
    assert result["found"] is True
    locations = [item for item in result["evidence"] if item["section"] == "location"]
    assert len(locations) == 3 and {item["entity"] for item in locations} == {
        "Teacher 0", "Teacher 1", "Teacher 2"}
    assert len(result["evidence"]) == 8


def test_search_context_does_not_repeat_a_chunk_already_found(ctx, monkeypatch):
    item = {**row("same", facts=None), "rank": 1.0}
    monkeypatch.setattr(tools, "search_chunks_text", lambda *args: [item])
    monkeypatch.setattr(tools, "find_entity_chunks", lambda *args: [item])
    result = run_tool(ctx, "search", {"query": "Claymore", "mode": "keyword", "read_sections": ["location"]})
    assert [item["chunk_id"] for item in result["evidence"]] == ["same"]


def test_search_diversifies_complete_effects_only_and_keeps_variant_evidence(ctx, monkeypatch):
    def effect(key, url, *, complete=True, section="effect"):
        return {**row(key, facts=None), "table_name": "rings", "section": section,
                "source_url": url, "rank": 1.0, "all_terms": complete}

    rows = [effect("first", "page1"), effect("variant", "page1"), effect("note", "page3", section="notes"),
            effect("partial", "page4", complete=False), effect("other", "page2")]
    monkeypatch.setattr(tools, "search_chunks_text", lambda *args: rows)
    result = run_tool(ctx, "search", {"query": "boost", "mode": "keyword", "limit": 5})
    assert [item["chunk_id"] for item in result["evidence"]] == ["first", "other", "note", "partial", "variant"]


def test_search_merges_only_identical_npc_enemy_passages_and_refills_limit(ctx, monkeypatch):
    def passage(key, table, body, url):
        return {**row(key, text=f"Entity: Knight | Table: {table} | Section: notes | Content: {body}",
                      facts=None), "section": "notes", "table_name": table, "source_url": url,
                "rank": 1.0, "metadata": {"entity_name": "Knight"}}

    rows = [passage("npc", "npcs", "same", "page1"), passage("copy", "enemies", "same", "page1"),
            passage("other", "enemies", "different", "page1"), passage("new", "enemies", "same", "page2")]
    monkeypatch.setattr(tools, "search_chunks_text", lambda *args: rows)
    result = run_tool(ctx, "search", {"query": "knight", "mode": "keyword", "limit": 3})
    assert [item["chunk_id"] for item in result["evidence"]] == ["npc", "other", "new"]
    assert "copy" not in ctx.evidence.items


@pytest.mark.parametrize("filter_source", ["request", "tool", None])
def test_search_context_respects_table_filters_and_uses_parent_identity(ctx, monkeypatch, filter_source):
    item = {**row("npc", facts=None), "table_name": "npcs", "entity_id": "npc-id", "rank": 1.0}
    monkeypatch.setattr(tools, "search_chunks_text", lambda *args: [item])
    monkeypatch.setattr(tools, "find_entity_chunks", Mock(return_value=[]))
    linked = Mock(return_value=[])
    monkeypatch.setattr(tools, "find_base_stats", linked)
    ctx.table_name = "npcs" if filter_source == "request" else None
    run_tool(ctx, "search", {"query": "knight", "mode": "keyword", "read_sections": ["stats"],
                             "table": "npcs" if filter_source == "tool" else None})
    if filter_source:
        linked.assert_not_called()
    else:
        linked.assert_called_once_with(ctx.connection, "npcs", "npc-id")


def test_get_entity_resolves_an_inexact_name_without_another_model_turn(ctx, monkeypatch):
    reader = Mock(side_effect=lambda connection, name, *args: [row()] if name == "Claymore" else [])
    monkeypatch.setattr(tools, "find_entity_chunks", reader)
    matches = [{"name": "Claymore", "table_name": "weapons", "score": 0.9}]
    monkeypatch.setattr(tools, "search_entity_names", lambda *args: matches)
    result = run_tool(ctx, "get_entity", {"name": "Claymor", "sections": ["location"], "limit": 2})
    assert result["found"] is True and result["matches"] == matches
    assert result["evidence"][0]["chunk_id"] == "a"
    assert reader.call_args.args == (ctx.connection, "Claymore", "weapons", ("location",), 2)


@pytest.mark.parametrize("name", ["Nobody", "X"])
def test_get_entity_with_no_matching_name_returns_no_evidence(ctx, monkeypatch, name):
    monkeypatch.setattr(tools, "find_entity_chunks", lambda *args: [])
    monkeypatch.setattr(tools, "search_entity_names", lambda *args: [])
    result = run_tool(ctx, "get_entity", {"name": name})
    assert result["found"] is False and result["matches"] == [] and result["evidence"] == []


def test_search_context_covers_each_requested_section(ctx, monkeypatch):
    monkeypatch.setattr(tools, "search_chunks_text", lambda *args: [{**row("base", facts=None), "rank": 1.0}])

    def read(connection, name, table, sections, limit):
        return [{**row(section, facts=None), "section": section} for section in sections][:limit]

    monkeypatch.setattr(tools, "find_entity_chunks", read)
    result = run_tool(ctx, "search", {"query": "teacher", "mode": "keyword",
                                      "read_sections": ["dialogue", "availability", "location"]})
    assert {item["section"] for item in result["evidence"]} >= {"dialogue", "availability", "location"}


def test_missing_section_returns_the_exact_entity_overview_without_changing_its_name(ctx, monkeypatch):
    reader = Mock(side_effect=[[], [row()]])
    monkeypatch.setattr(tools, "find_entity_chunks", reader)
    names = Mock(side_effect=AssertionError("An existing name should not be resolved to another entity"))
    monkeypatch.setattr(tools, "search_entity_names", names)
    result = run_tool(ctx, "get_entity", {"name": "Claymore", "sections": ["location"]})
    assert result["found"] is True and result["requested_sections_missing"] == ["location"]
    assert result["evidence"][0]["chunk_id"] == "a"
    names.assert_not_called()


def test_empty_section_candidates_do_not_use_up_the_context_budget(ctx, monkeypatch):
    primary = [{**row(str(index), facts=None), "table_name": "npcs", "rank": 1.0,
                "metadata": {"entity_name": f"Teacher {index}"}} for index in range(5)]
    monkeypatch.setattr(tools, "search_chunks_text", lambda *args: primary)

    def read(connection, name, *args):
        return [{**row("location", facts=None), "section": "location"}] if name == "Teacher 3" else []

    monkeypatch.setattr(tools, "find_entity_chunks", read)
    result = run_tool(ctx, "search", {"query": "teacher", "mode": "keyword", "read_sections": ["location"]})
    assert any(item["section"] == "location" for item in result["evidence"])
