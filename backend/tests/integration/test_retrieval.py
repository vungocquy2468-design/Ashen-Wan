import os

import re

import pytest
from sqlalchemy import text

from app.rag.retriever import retrieve
from app.storage.postgres.connection import get_engine
from app.rag.query_planner import PlannedSearch, inserted_names
from app.storage.postgres.repositories import find_alias_candidates, find_named_chunks, find_teaching_chunks, get_planner_context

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


def test_missing_and_ambiguous_variants_never_substitute(connection):
    for query in ["Lothric Knight Sword Heavy +99", "Lothric Knight Sword Heavy +9 và +10"]:
        result = retrieve(connection, None, query)
        assert result["items"] == [] and result["warnings"]


def test_table_filter_is_respected(connection):
    result = retrieve(connection, None, "Lothric Knight Sword Heavy +10", table_name="npcs")
    assert result["items"] == []


@pytest.mark.parametrize("query", ["What services does Blacksmith Andre provide?",
                                   "Blacksmith Andre giúp người chơi làm những gì?"])
def test_general_npc_questions_include_service_evidence(connection, query):
    rows = find_named_chunks(connection, ["Blacksmith Andre"], query, 5)
    assert rows[0]["section"] == "general_information"
    assert "Repair of broken equipment" in rows[0]["text"]
    assert "Allotment of Estus" in rows[0]["text"]


@pytest.mark.parametrize("query", ["Blacksmith Andre HP stats", "Thông số HP của Blacksmith Andre"])
def test_explicit_stat_questions_keep_stats_first(connection, query):
    rows = find_named_chunks(connection, ["Blacksmith Andre"], query, 5)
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
    rows = find_alias_candidates(connection, "Rosaria")
    assert any(row["table_name"] == "npcs" for row in rows)
    assert not any(row["table_name"] in ("npcs_stats", "consumables", "covenant_items") for row in rows)


def test_service_intent_has_priority_over_generic_stat_word(connection):
    rows = find_named_chunks(connection, ["Rosaria, Mother of Rebirth"], "Rosaria phân bổ lại thông số", 5)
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


def test_planner_context_contains_only_real_candidate_ids(connection):
    result = get_planner_context(connection, "Rosaria")
    assert "npcs" in result["allowed_tables"] and 0 < len(result["candidates"]) <= 20
    assert any(row["name"] == "Rosaria, Mother of Rebirth" for row in result["candidates"])
    for row in result["candidates"]:
        assert connection.scalar(text("SELECT count(*) FROM entities WHERE table_name=:table AND entity_id=:id AND name=:name"),
                                 {"table": row["table_name"], "id": row["entity_id"], "name": row["name"]}) == 1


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


def test_planner_context_keeps_full_names_from_question(connection):
    # C01: Fire/Keeper là từ chung nên alias token không tìm ra Fire Keeper.
    result = get_planner_context(connection, "Fire Keeper giúp Ashen One như thế nào?")
    rows = [(row["name"], row["table_name"]) for row in result["candidates"]]
    assert rows[0] == ("Fire Keeper", "npcs")
    assert ("Fire Keeper", "npcs_stats") not in rows and ("Fire", "infusions") not in rows


@pytest.mark.parametrize("query,table_name,known,expected", [
    ("Fire Keeper level up function role", "npcs", {"Fire Keeper"}, set()),
    ("Pharis's Hat armor set leather armor", "armor_sets", {"Pharis's Hat"}, set()),
    ("Yoel of Londor draw out true strength", "npcs", {"Yoel of Londor"}, set()),
    ("Fallen Knight lore knights disbanded fled", None, {"Fallen Knight"}, set()),
    ("pyromancy teacher Cornyx of the Great Swamp", "npcs", set(), {"Cornyx of the Great Swamp"}),
])
def test_inserted_names_ignore_descriptions_but_catch_new_identities(connection, query, table_name, known, expected):
    assert inserted_names(connection, PlannedSearch(query=query, table_name=table_name, entity_ids=[]), known) == expected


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
