"""Công cụ agent trên PostgreSQL thật, không gọi model; search dùng mode=keyword, không cần Qdrant."""
import json
import os

import pytest
from sqlalchemy import text

from app.rag.agent import loop, tools
from app.rag.agent.answer import check_answer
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


def test_two_turn_descriptive_comparison_from_real_passages(ctx, monkeypatch):
    monkeypatch.setattr(tools, "_vector_items", lambda *args: [])

    def call(name, args, key):
        return {"type": "function_call", "name": name, "call_id": key, "arguments": json.dumps(args)}

    def model(prompt, inputs, declarations, allowed):
        if len(inputs) == 1:
            return [call("search", {"query": query, "table": "rings", "read_sections": ["effect"]}, key)
                    for query, key in [("hồi máu khi chí mạng", "hp"), ("restore FP on critical attacks", "fp")]]
        results = [json.loads(step["output"]) for step in inputs if step.get("type") == "function_call_output"]
        citations = []
        for result, name, quote in zip(results, ["Aldrich's Ruby", "Aldrich's Sapphire"],
                                       ["Recover 85 HP", "Recover 15 FP"], strict=True):
            item = next(row for row in result["evidence"] if row["entity"] == name and quote in row["text"])
            assert item["table"] == "rings"
            citations.append({"chunk_id": item["chunk_id"], "quote": quote})
        return [call("final_answer", {"status": "answer", "citations": citations,
                     "answer": "Chí mạng hồi 85 HP với Aldrich's Ruby [1] và 15 FP với Aldrich's Sapphire [2]."}, "end")]

    monkeypatch.setattr(loop, "call_agent", model)
    run = loop.run_agent(ctx, "Nhẫn nào hồi máu, nhẫn nào hồi FP khi chí mạng?", [], max_rounds=3, max_calls=4)
    checked = check_answer(run.final, run.evidence)
    assert run.requests == 2 and checked.dropped == 0 and len(checked.sources) == 2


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
    prompt, declarations = loop.agent_setup(ctx.connection, 3)
    names = ctx.connection.execute(text("SELECT DISTINCT table_name FROM chunks ORDER BY table_name")).scalars().all()
    assert f"Tables: {', '.join(names)}" in prompt
    for tool in declarations:
        if tool["name"] in {"search", "get_entity", "find_entity"}:
            assert tool["parameters"]["properties"]["table"]["anyOf"][0]["enum"] == names


@pytest.mark.parametrize("tool,name,view,section,expected", [
    ("get_entity", "Great Heal", "miracles", "requirements", "faith_requirement: 25"),
    ("find_entity", "Atonement", "miracles", "stats", "fp_cost: 15"),
    ("find_entity", "Crystal Magic Weapon", "sorceries", "effect", "Magic damage"),
    ("get_entity", "Spook", "sorceries", "effect", "Silences"),
    ("find_entity", "Green Blossom", "consumables", "effect", "Stamina Regen"),
    ("get_entity", "Carthus Rouge", "consumables", "effect", "bleed"),
    ("get_entity", "Charcoal Pine Resin", "consumables", "effect", "fire damage"),
    ("get_entity", "Rapport", "pyromancies", "effect", "ally"),
])
def test_view_filters_reach_the_canonical_passage(ctx, tool, name, view, section, expected):
    result = run_tool(ctx, tool, {"name": name, "table": view, "sections": [section], "limit": 3})
    table = "items" if view == "consumables" else "spells"
    assert result["requested_table"] == view and result["resolved_table"] == table
    assert any(x["entity"] == name and expected in x["text"] for x in result["evidence"])
    assert all(x["table"] == table for x in result["evidence"])
    if section != "effect":
        assert result["resolved_sections"] == ["facts"]


def test_search_alias_honors_requested_context_on_the_canonical_table(ctx):
    ctx.table_name = "miracles"
    result = run_tool(ctx, "search", {"query": "Atonement", "mode": "keyword",
                                      "read_sections": ["stats", "requirements"]})
    assert result["resolved_table"] == "spells" and result["resolved_sections"] == ["facts"]
    assert all(item["table"] == "spells" for item in result["evidence"])
    assert any("fp_cost: 15" in item["text"] for item in result["evidence"])


def test_npc_source_can_establish_the_summoning_condition(ctx):
    # Keep the frozen pilot score separate from this check of the alternative source.
    result = run_tool(ctx, "get_entity", {"name": "Sirris of the Sunless Realms", "table": "npcs",
                                          "sections": ["general_information"]})
    assert any("Speak with Sirris once more in Firelink Shrine" in item["source_text"] and
               "she can be summoned for the Abyss Watchers" in item["source_text"]
               for item in result["evidence"])


def test_single_short_effect_carries_its_own_vietnamese_translation(ctx):
    result = run_tool(ctx, "get_entity", {"name": "Purging Stone", "table": "items", "sections": ["effect"]})
    item = result["evidence"][0]
    assert item["quote_hint"] == "Cures hollowing."
    final = tools.FinalAnswer(status="answer", answer="Dùng Purging Stone [1].", citations=[
        {"chunk_id": item["chunk_id"], "quote": item["quote_hint"],
         "text_vi": "Đối tượng: Purging Stone | Bảng: items | Mục: Hiệu ứng | Nội dung: Chữa hollowing."}])
    checked = check_answer(final, ctx.evidence)
    assert checked.dropped == 0 and checked.sources[0]["text_vi"].endswith("Chữa hollowing.")


def test_two_ring_effects_keep_separate_quotes_and_translations(ctx, monkeypatch):
    def call(name, args, key):
        return {"type": "function_call", "name": name, "call_id": key, "arguments": json.dumps(args)}

    names = ["Estus Ring", "Ashen Estus Ring"]

    def model(prompt, inputs, declarations, allowed):
        if len(inputs) == 1:
            return [call("get_entity", {"name": n, "table": "rings", "sections": ["effect"]}, str(i))
                    for i, n in enumerate(names)]
        citations = []
        outputs = [json.loads(step["output"]) for step in inputs if step.get("type") == "function_call_output"]
        for result, resource in zip(outputs, ["HP", "FP"], strict=True):
            item = next(item for item in result["evidence"] if resource in item["text"])
            assert resource in item["quote_hint"] and item["quote_hint"] in item["source_text"]
            citations.append({"chunk_id": item["chunk_id"], "quote": item["quote_hint"],
                              "text_vi": f"{item['entity']} tăng 20% lượng {resource} hồi từ bình."})
        return [call("final_answer", {"status": "answer", "answer": "Estus Ring tăng HP [1], Ashen Estus Ring tăng FP [2].",
                                      "citations": citations}, "end")]

    monkeypatch.setattr(loop, "call_agent", model)
    run = loop.run_agent(ctx, "So hai nhẫn Estus", [], max_rounds=3, max_calls=4)
    checked = check_answer(run.final, run.evidence)
    assert run.requests == 2 and checked.dropped == 0
    assert [x["entity_name"] for x in checked.sources] == names
    assert all(resource in item["text_vi"] for item, resource in zip(checked.sources, ["HP", "FP"], strict=True))


def test_lloyd_comparison_uses_two_independent_effects_and_short_ids(ctx, monkeypatch):
    names = ["Lloyd's Sword Ring", "Lloyd's Shield Ring"]

    def call(name, args, key):
        return {"type": "function_call", "name": name, "call_id": key, "arguments": json.dumps(args)}

    def model(prompt, inputs, declarations, allowed):
        if len(inputs) == 1:
            return [call("get_entity", {"name": n, "table": "rings", "sections": ["effect"]}, str(i))
                    for i, n in enumerate(names)]
        outputs = [json.loads(s["output"])["evidence"] for s in inputs if s.get("type") == "function_call_output"]
        citations = []
        for items, value, label in zip(outputs, ["10%", "20%"], ["AR", "hấp thụ"], strict=True):
            item = next(i for i in items if value in i.get("quote_hint", ""))
            assert item["chunk_id"].startswith("source-")
            citations.append({"chunk_id": item["chunk_id"], "quote": item["quote_hint"],
                              "text_vi": f"Tăng {value} {label} khi HP trên 99%."})
        return [call("final_answer", {"status": "answer", "comparison_entities": names,
                                     "answer": "Khi HP trên 99%, Sword tăng 10% AR [1], Shield tăng hấp thụ 20% [2].",
                                     "citations": citations}, "end")]

    monkeypatch.setattr(loop, "call_agent", model)
    run = loop.run_agent(ctx, "So hai nhẫn Lloyd", [], max_rounds=3, max_calls=4)
    checked = check_answer(run.final, run.evidence)
    assert run.requests == 2 and not checked.dropped and not checked.missing_reference
    assert not checked.missing_numbers and not checked.unmarked
    assert [s["entity_name"] for s in checked.sources] == names
    assert all(len(s["chunk_id"]) == 64 and s["text_vi"] for s in checked.sources)
    run.final.citations[1].quote = run.final.citations[0].quote
    assert check_answer(run.final, run.evidence).missing_reference


def test_keyword_search_prefers_the_exact_phrase(ctx):
    result = run_tool(ctx, "search", {"query": "Coiled Sword", "mode": "keyword"})
    assert all("coiled sword" in item["text"].lower() for item in result["evidence"])


def test_search_reads_location_in_the_same_call(ctx):
    result = run_tool(ctx, "search", {"query": "Cornyx pyromancy", "mode": "keyword", "table": "npcs",
                                      "limit": 1, "read_sections": ["location"]})
    locations = [item for item in result["evidence"] if item["section"] == "location"]
    assert locations and any("Undead Settlement" in item["text"] for item in locations)
    assert all(item["chunk_id"] in ctx.evidence.items for item in result["evidence"])


@pytest.mark.parametrize("query", ["farm souls", "fastest way to farm souls", "cách farm soul nhanh nhất trong ds3"])
def test_search_connects_a_method_to_location_mechanism_and_reward(ctx, query):
    result = run_tool(ctx, "search", {"query": query, "mode": "keyword", "limit": 5,
                                      "read_sections": ["location", "general_information", "stats"]})
    knight = [item for item in result["evidence"] if item["entity"] == "Drakeblood Knight"]
    assert any("farm souls" in item["text"] for item in knight)
    assert any("Dragon-Kin Mausoleum" in item["text"] for item in knight)
    assert any("continuously be summoned" in item["source_text"] for item in knight)
    assert any("ng: 0" in item["text"] and "souls: 4,000" in item["text"] for item in knight)
    assert all(ctx.evidence.items[item["chunk_id"]]["source_url"] for item in knight)
    assert len(result["evidence"]) <= 5 + 3 * 3


def test_search_stats_context_prefers_the_main_boss_in_ng(ctx):
    result = run_tool(ctx, "search", {"query": "Pontiff Sulyvahn", "mode": "keyword",
                                      "read_sections": ["stats"]})
    assert any(item["entity"] == "Pontiff Sulyvahn" and "variant: Main | ng: 0" in item["text"]
               and "souls: 28,000" in item["text"] for item in result["evidence"])


def test_hybrid_farm_note_includes_the_actual_mechanism_inside_five_hits(ctx, monkeypatch):
    # Use real keyword matches and SQL passages even without a local embedding model.
    monkeypatch.setattr(tools, "_vector_items", lambda *_: [])
    result = run_tool(ctx, "search", {"query": "cách farm soul nhanh nhất trong ds3", "limit": 5})
    assert len(result["evidence"]) == len(ctx.evidence.items) == 5
    knight = [r["source_text"] for r in result["evidence"] if r["entity"] == "Drakeblood Knight"]
    assert any("farm souls" in passage for passage in knight)
    assert any("continuously be summoned" in passage for passage in knight)


def test_overviews_respect_table_and_support_both_rewards(ctx):
    names = ["Gundyr's Halberd", "Prisoner's Chain"]
    rows = tools.find_search_overviews(ctx.connection, names, tools.SECTIONS, "soul_transposition")
    assert {r["table_name"] for r in rows} == {"soul_transposition"}
    assert {r["metadata"]["entity_name"] for r in rows} == set(names)
    assert len({r["facts"]["boss_soul"] for r in rows}) == 1
    assert all(r["source_url"] and r["section"] == "facts" for r in rows)


def test_vietnamese_alias_honors_explicit_tool_filters(ctx):
    result = run_tool(ctx, "get_entity", {"name": "ông hành", "table": "npcs", "sections": ["location"]})
    assert result["candidate_name"] == "Siegward of Catarina"
    assert result["requested_name"] == "ông hành"
    assert result["evidence"] and all(i["table"] == "npcs" for i in result["evidence"])
    missing = run_tool(ctx, "get_variant", {"name": "FUGS", "level": "+99", "infusion": "Unique"})
    assert missing["candidate_name"] == "Fume Ultra Greatsword" and not missing["evidence"]


def test_vietnamese_search_uses_only_real_evidence(ctx, monkeypatch):
    monkeypatch.setattr(tools, "_vector_items", lambda *_: [])
    result = run_tool(ctx, "search", {"query": "khiên cỏ hồi thể lực", "table": "shields", "limit": 5})
    assert 0 < len(result["evidence"]) <= 5
    assert any(i["entity"] == "Grass Crest Shield" for i in result["evidence"])
    assert all(i["table_name"] == "shields" and i["source_url"] for i in ctx.evidence.items.values())


def test_two_turn_advice_can_cite_multiple_real_sources(ctx, monkeypatch):
    """Chỉ giả lập quyết định model. ID nguồn lấy từ kết quả công cụ thật trong lượt đầu."""
    def call(name, args, key):
        return {"type": "function_call", "name": name, "call_id": key, "arguments": json.dumps(args)}

    def model(prompt, inputs, tools, allowed):
        if len(inputs) == 1:
            return [call("search", {"query": "farm souls", "mode": "keyword",
                                    "read_sections": ["location", "general_information", "stats"]}, "method"),
                    call("get_entity", {"name": "Shield of Want", "sections": ["effect"]}, "bonus")]
        results = [json.loads(step["output"]) for step in inputs if step.get("type") == "function_call_output"]
        assert len(results) == 2 and all(r["turns_left"] == 2 for r in results)
        sources = {(item["entity"], item["section"]): item["chunk_id"]
                   for result in results for item in result["evidence"]}
        citations = [{"chunk_id": sources[(name, section)], "quote": quote} for name, section, quote in [
            ("Drakeblood Knight", "location", "Dragon-Kin Mausoleum Bonfire"),
            ("Drakeblood Knight", "general_information", "continuously be summoned"),
            ("Drakeblood Knight", "stats", "souls: 4,000"),
            ("Shield of Want", "effect", "+20% Souls gained while held")]]
        return [call("final_answer", {"status": "answer", "citations": citations, "answer": (
            "Gần Dragon-Kin Mausoleum [1], Drakeblood Knight được triệu hồi lại [2], cho 4.000 souls ở NG [3]. "
            "Cầm Shield of Want tăng 20% souls [4]. Chưa đủ số liệu để xác nhận đây là cách nhanh nhất.")}, "end")]

    monkeypatch.setattr(loop, "call_agent", model)
    run = loop.run_agent(ctx, "cách farm soul nhanh nhất trong ds3", [], max_rounds=3, max_calls=4)
    checked = check_answer(run.final, run.evidence)
    assert run.requests == 2 and run.final.status == "answer"
    assert checked.dropped == 0 and len(checked.sources) == 4
    assert {item["entity_name"] for item in checked.sources} == {"Drakeblood Knight", "Shield of Want"}


@pytest.mark.parametrize("name,expected,infusion,level,damage", [
    ("claymor", "Claymore", "Raw", "+5", "262"),
    ("Uchi", "Uchigatana", "Sharp", "+10", "212"),
    ("Lothric Knigt Sword", "Lothric Knight Sword", "Raw", "+5", "223"),
])
def test_variant_returns_labeled_candidate_with_exact_upgrade(ctx, name, expected, infusion, level, damage):
    result = run_tool(ctx, "get_variant", {"name": name, "level": level, "infusion": infusion})
    assert result["requested_name"] == name and result["candidate_name"] == expected
    item, = result["evidence"]
    assert (item["entity"], item["level"], item["infusion"]) == (expected, level, infusion)
    assert item["stats"]["Physical"] == damage


@pytest.mark.parametrize("level,infusion", [("+99", "Heavy"), ("+10", "Boss")])
def test_candidate_never_changes_invalid_upgrade(ctx, level, infusion):
    result = run_tool(ctx, "get_variant", {"name": "claymor", "level": level, "infusion": infusion})
    assert result["candidate_name"] == "Claymore" and not result["found"]
    assert not result["evidence"] and not ctx.evidence.stats


def test_two_turn_comparison_uses_both_exact_upgrades_and_citations(ctx, monkeypatch):
    def call(name, args, key):
        return {"type": "function_call", "name": name, "call_id": key, "arguments": json.dumps(args)}

    def model(prompt, inputs, tools, allowed):
        if len(inputs) == 1:
            return [call("get_variant", {"name": name, "level": "+10", "infusion": "Heavy"}, str(index))
                    for index, name in enumerate(("claymor", "Lothric Knight Sword"))]
        outputs = [json.loads(step["output"]) for step in inputs if step.get("type") == "function_call_output"]
        assert len(outputs) == 2 and outputs[0]["candidate_name"] == "Claymore"
        rows = [result["evidence"][0] for result in outputs]
        return [call("final_answer", {"status": "answer", "answer": (
            "Cùng Heavy +10, sát thương vật lý gốc của Claymore là 255 [1], Lothric Knight Sword là 190 [2]."),
            "citations": [{"chunk_id": item["chunk_id"], "quote": f"physical_damage: {item['stats']['Physical']}"}
                          for item in rows], "stat_ids": [item["stat_id"] for item in rows]}, "end")]

    monkeypatch.setattr(loop, "call_agent", model)
    run = loop.run_agent(ctx, "So dame vật lý gốc claymor và Lothric Knight Sword cùng Heavy +10",
                         [], max_rounds=3, max_calls=4)
    checked = check_answer(run.final, run.evidence)
    assert run.requests == 2 and checked.dropped == 0 and len(checked.sources) == 2
    assert [stat["attributes"]["Physical"] for stat in checked.stats] == ["255", "190"]
    assert all(stat["level"] == "+10" and stat["infusion"] == "Heavy" for stat in checked.stats)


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
