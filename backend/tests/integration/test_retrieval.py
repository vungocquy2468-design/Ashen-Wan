import os

import re

import pytest
from sqlalchemy import text

from app.rag.entity_resolution import alias_tokens
from app.rag.query_intent import section_priority
from app.rag.retriever import retrieve
from app.storage.postgres.connection import get_engine
from app.storage.postgres.repositories import (find_alias_candidates, find_named_chunks, find_similar_name,
                                               find_teaching_chunks)

pytestmark = pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Set TEST_POSTGRES=1")


@pytest.fixture
def connection():
    engine = get_engine()
    try:
        with engine.connect() as value:
            value.execute(text("SET TRANSACTION READ ONLY"))
            yield value
    finally:
        engine.dispose()


@pytest.mark.parametrize("infusion,level,damage", [("Heavy", "+0", "100"), ("Heavy", "+10", "190"),
                                                  ("Sharp", "+10", "190"), ("Chaos", "+5", "97")])
def test_variant_uses_exact_postgres_facts(connection, infusion, level, damage):
    result = retrieve(connection, None, f"Lothric Knight Sword {infusion} {level} physical damage?")
    assert result["mode"] == "structured"
    assert result["items"]
    for item in result["items"]:
        assert (item["level"], item["infusion"]) == (level, infusion)
        assert item["facts"]["physical_damage"] == damage
        assert item["source_url"]


@pytest.mark.parametrize("query,expected", [
    ("Claymor Heavy +10", "Claymore"),
    ("Sunset Sheild defense stats", "Sunset Shield"),
    ("Lothric Knigt Sword Heavy +10 physical damage?", "Lothric Knight Sword"),
    ("Claymore Heavy +10", None),  # Tên đúng nguyên văn: không cần khớp mờ.
    ("karla dark sorceries", None),  # Không tên nào đủ giống: không đoán.
])
def test_similar_name_uses_trigram_match(connection, query, expected):
    assert find_similar_name(connection, query) == expected


def test_typo_variant_returns_exact_facts(connection):
    result = retrieve(connection, None, "Claymor Heavy +10 có sát thương vật lý bao nhiêu?")
    assert result["mode"] == "structured"
    assert result["items"]
    assert all(item["entity_name"] == "Claymore" and item["level"] == "+10" for item in result["items"])


def test_missing_and_ambiguous_variants_never_substitute(connection):
    for query in ["Lothric Knight Sword Heavy +99", "Lothric Knight Sword Heavy +9 và +10"]:
        result = retrieve(connection, None, query)
        assert result["items"] == [] and result["warnings"]


def test_comparison_returns_both_exact_variants(connection):
    result = retrieve(connection, None, "Claymore Heavy +10 vs Lothric Knight Sword Heavy +10")
    assert not result["warnings"]
    assert {r["entity_name"] for r in result["items"]} == {"Claymore", "Lothric Knight Sword"}
    assert all(r["level"] == "+10" and r["infusion"] == "Heavy" for r in result["items"])


def test_named_teachers_include_short_and_full_names(connection):
    result = retrieve(connection, None, "Karla và Cornyx dạy phép gì?")
    assert not result["warnings"]
    assert {r["entity_name"] for r in result["items"]} == {"Karla", "Cornyx of the Great Swamp"}


@pytest.mark.parametrize("weapon,boss", [("Moonlight Greatsword", "Oceiros, The Consumed King"),
                                         ("Vordt's Great Hammer", "Vordt of the Boreal Valley")])
def test_transposition_includes_recipe_drop_and_location(connection, weapon, boss):
    result = retrieve(connection, None, f"Which boss soul makes {weapon} and where is the boss?")
    recipe, location = result["items"][:2]
    assert recipe["table_name"] == "soul_transposition" and recipe["entity_name"] == weapon
    assert location["entity_name"] == boss and location["section"] == "location"
    assert any(r["entity_name"] == boss and r["section"] == "item_drops"
               and recipe["facts"]["boss_soul"] in r["text"] for r in result["items"])


def test_table_filter_is_respected(connection):
    result = retrieve(connection, None, "Lothric Knight Sword Heavy +10", table_name="npcs")
    assert result["items"] == []


@pytest.mark.parametrize("query", ["What services does Blacksmith Andre provide?",
                                   "Blacksmith Andre giúp người chơi làm những gì?"])
def test_general_npc_questions_include_service_evidence(connection, query):
    rows = find_named_chunks(connection, ["Blacksmith Andre"], section_priority(query), 5)
    assert rows[0]["section"] == "general_information"
    assert "Repair of broken equipment" in rows[0]["text"]
    assert "Allotment of Estus" in rows[0]["text"]


@pytest.mark.parametrize("query", ["Blacksmith Andre HP stats", "Thông số HP của Blacksmith Andre"])
def test_explicit_stat_questions_keep_stats_first(connection, query):
    rows = find_named_chunks(connection, ["Blacksmith Andre"], section_priority(query), 5)
    assert rows[0]["section"] == "stats"
    assert "hp:" in rows[0]["text"]


def test_short_rosaria_name_resolves_to_services_without_vector(connection, monkeypatch):
    from app.rag import retriever

    monkeypatch.setattr(retriever, "semantic_items", lambda *args: [])
    result = retrieve(connection, None, "Rosaria có thể làm gì cho người chơi phân bổ gì ấy nhỉ")
    assert any("Pale Tongue" in item["text"] for item in result["items"])
    assert all(item["entity_name"] == "Rosaria, Mother of Rebirth" for item in result["items"])
    assert all(item["table_name"] == "npcs" for item in result["items"])


def test_ambiguous_short_name_returns_evidence_for_each_entity(connection, monkeypatch):
    from app.rag import retriever

    monkeypatch.setattr(retriever, "semantic_items", lambda *args: pytest.fail("Structured evidence is enough"))
    result = retrieve(connection, None, "Rosaria")
    assert not result.get("needs_clarification") and result["items"]
    names = [item["entity_name"] for item in result["items"]]
    assert names[0] == "Rosaria, Mother of Rebirth" and len(set(names)) > 1
    assert "Ambiguous name" in result["warnings"][0]


def test_table_filter_can_disambiguate_short_name(connection, monkeypatch):
    from app.rag import retriever

    monkeypatch.setattr(retriever, "semantic_items", lambda *args: [])
    result = retrieve(connection, None, "Rosaria", table_name="npcs")
    assert result["items"] and not result.get("needs_clarification", False)
    assert all(item["table_name"] == "npcs" for item in result["items"])


def test_alias_candidates_exclude_stats_and_view_rows(connection):
    rows = find_alias_candidates(connection, alias_tokens("Rosaria"))
    assert any(row["table_name"] == "npcs" for row in rows)
    assert not any(row["table_name"] in ("npcs_stats", "consumables", "covenant_items") for row in rows)


def test_service_intent_has_priority_over_generic_stat_word(connection):
    rows = find_named_chunks(connection, ["Rosaria, Mother of Rebirth"], section_priority("Rosaria phân bổ lại thông số"), 5)
    assert rows[0]["section"] == "general_information"


def test_related_item_question_does_not_scope_vector_search_to_npc(connection, monkeypatch):
    from app.rag import retriever

    filters = []

    def semantic(connection, client, query, limit, table_name):
        filters.append(table_name)
        return []

    monkeypatch.setattr(retriever, "semantic_items", semantic)
    retrieve(connection, None, "Vật phẩm nào đưa cho Andre để tăng số lần sử dụng bình Estus?")
    assert filters == [None]


def test_teacher_lookup_reads_roles_from_npc_evidence(connection):
    from app.rag.query_intent import learning_topic

    topic = learning_topic("Ai dạy hỏa thuật?")
    rows = find_teaching_chunks(connection, topic, 5)
    names = {row["metadata"]["entity_name"] for row in rows}
    assert {"Cornyx of the Great Swamp", "Karla"} <= names
    assert all(row["table_name"] == "npcs" for row in rows)
    assert all(row["section"] in ("general_information", "facts", "description") for row in rows)


def test_natural_learning_question_returns_teacher_evidence(connection, monkeypatch):
    from app.rag import retriever

    semantic_queries = []

    def semantic(connection, client, query, limit, table_name):
        semantic_queries.append((query, table_name))
        return []

    monkeypatch.setattr(retriever, "semantic_items", semantic)
    result = retrieve(connection, None, "tôi muốn học phép thuật hỏa thì học ở ai")
    assert result["mode"] == "hybrid"
    assert {"Cornyx of the Great Swamp", "Karla"} <= {x["entity_name"] for x in result["items"]}
    assert "pyromancy" in semantic_queries[0][0] and semantic_queries[0][1] == "npcs"


def test_learning_intent_respects_explicit_table_filter(connection, monkeypatch):
    from app.rag import retriever

    filters = []
    monkeypatch.setattr(retriever, "semantic_items", lambda *args: filters.append(args[-1]) or [])
    result = retrieve(connection, None, "học hỏa thuật ở ai", table_name="weapons")
    assert result["items"] == []
    assert filters == ["weapons"]


@pytest.mark.parametrize("query,expected", [
    # Thiếu cấp: lấy cấp thấp nhất và cao nhất của infusion đã nêu.
    ("Lothric Knight Sword Heavy có sát thương bao nhiêu?", {("+0", "Heavy"), ("+10", "Heavy")}),
    # Thiếu infusion: lấy nhánh nâng cấp chuẩn ở cấp đã nêu.
    ("Claymore +10 physical damage?", {("+10", "Physical")}),
])
def test_missing_stat_condition_is_answered_with_real_variants(connection, query, expected):
    result = retrieve(connection, None, query)
    assert result["mode"] == "structured" and result["items"]
    assert {(item["level"], item["infusion"]) for item in result["items"]} == expected


def test_phrase_without_entity_finds_chunks_that_mention_it(connection):
    from app.storage.postgres.repositories import find_phrase_chunks

    rows = find_phrase_chunks(connection, "coiled sword", ("fragment",), 20)
    names = {row["metadata"]["entity_name"] for row in rows}
    assert {"Iudex Gundyr", "Cemetery of Ash"} <= names
    assert all(re.search(r"coiled sword(?! fragment)", row["text"].lower()) for row in rows)


def test_honorific_short_name_resolves_npc_without_vector(connection, monkeypatch):
    from app.rag import retriever

    monkeypatch.setattr(retriever, "semantic_items", lambda *args: [])
    result = retrieve(connection, None, "bà Rosaria đổi chỉ số được không?")
    assert not result.get("needs_clarification") and result["items"]
    assert all(item["entity_name"] == "Rosaria, Mother of Rebirth" for item in result["items"])
