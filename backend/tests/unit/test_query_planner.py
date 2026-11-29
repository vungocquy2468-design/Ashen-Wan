from unittest.mock import Mock

import pytest

from app.rag import query_planner as planner
from app.rag.generator import GeminiError

# Câu không có tên thực thể, cấp/infusion hay chủ đề học phép: quy tắc không hiểu, cần planner.
UNCLEAR = "Ai bán sách pyromancy?"


def plan(**changes):
    return planner.QueryPlan(**{"action": "retrieve", "resolved_question": "Who sells pyromancy tomes?",
        "search_queries": [{"query": "pyromancy tome merchant", "table_name": "npcs", "entity_ids": []}],
        "clarifying_question": None, "options": [], "reason": "Find a merchant", **changes})


@pytest.fixture
def context(monkeypatch):
    value = {"allowed_tables": ["npcs", "items"], "candidates": [
        {"name": "Rosaria, Mother of Rebirth", "table_name": "npcs", "entity_id": "rosaria"},
        {"name": "Soul of Rosaria", "table_name": "items", "entity_id": "soul"}]}
    monkeypatch.setattr(planner, "get_planner_context", lambda *args: value)
    monkeypatch.setattr(planner, "find_query_names", lambda *args: [])
    return value


def test_planner_sends_real_context_without_invented_history(context, monkeypatch):
    request = Mock(return_value=plan())
    monkeypatch.setattr(planner, "request_json", request)
    result = planner.plan_question(None, UNCLEAR)
    assert result.action == "retrieve"
    payload = request.call_args.args[1]
    assert payload["history"] == [] and payload["retrieval_feedback"] is None and payload["plan_feedback"] is None
    assert payload["candidates"] == context["candidates"]


@pytest.mark.parametrize("query,names", [
    ("Fire Keeper giúp gì?", ["Fire Keeper"]),                       # tên đầy đủ
    ("Lothric Knight Sword Heavy +10", ["Lothric Knight Sword"]),    # biến thể
    ("tôi muốn học hỏa thuật ở ai?", []),                            # chủ đề học phép
    ("Rosaria", []),                                                 # tên ngắn/mơ hồ: trả lời cho mọi đối tượng
])
def test_questions_the_rules_understand_skip_gemini(context, monkeypatch, query, names):
    monkeypatch.setattr(planner, "find_query_names", lambda *args: names)
    monkeypatch.setattr(planner, "request_json", lambda *args: pytest.fail("Rules already handle this question"))
    assert planner.plan_question(None, query) is None


@pytest.mark.parametrize("draft", [
    lambda: plan(search_queries=[]),
    lambda: plan(search_queries=[{"query": "npcs", "table_name": "npcs", "entity_ids": []}]),
    lambda: plan(search_queries=[{"query": "x", "table_name": "private", "entity_ids": []}]),
    lambda: plan(search_queries=[{"query": "x", "table_name": "npcs", "entity_ids": ["invented"]}]),
    lambda: plan(search_queries=[{"query": "x", "table_name": "items", "entity_ids": ["rosaria"]}]),
    lambda: plan(action="insufficient_evidence", search_queries=[]),
    lambda: plan(action="clarify", search_queries=[], clarifying_question=None),
    # Không bắt người dùng chọn giữa các đối tượng, kể cả khi lựa chọn là thật.
    lambda: plan(action="clarify", search_queries=[], clarifying_question="Which one?",
                 options=[{"name": "Soul of Rosaria", "table_name": "items"}]),
])
def test_invalid_plans_are_never_used(context, monkeypatch, draft):
    # Kế hoạch sai được sửa một lượt; vẫn sai thì dùng câu gốc (None), không dùng kế hoạch.
    request = Mock(side_effect=lambda *args: draft())
    monkeypatch.setattr(planner, "request_json", request)
    assert planner.plan_question(None, UNCLEAR) is None
    assert request.call_count == 2


def test_model_cannot_change_explicit_table_filter(context, monkeypatch):
    monkeypatch.setattr(planner, "request_json", lambda *args: plan())
    assert planner.plan_question(None, UNCLEAR, table_name="items") is None


def test_unknown_table_filter_is_rejected(context):
    with pytest.raises(ValueError):
        planner.plan_question(None, UNCLEAR, table_name="private")


def test_model_cannot_invent_or_drop_numeric_conditions(context, monkeypatch):
    monkeypatch.setattr(planner, "request_json", lambda *args: plan())
    assert planner.plan_question(None, "Ai bán sách pyromancy giá 200 souls?") is None


def test_rejected_plan_is_repaired_once_with_specific_error(context, monkeypatch):
    monkeypatch.setattr(planner, "find_query_names", lambda connection, query, table_name=None:
                        ["Cornyx"] if "Cornyx" in query else [])
    request = Mock(side_effect=[
        plan(search_queries=[{"query": "pyromancy tome Cornyx", "table_name": "npcs", "entity_ids": []}]),
        plan()])
    monkeypatch.setattr(planner, "request_json", request)
    result = planner.plan_question(None, UNCLEAR)
    assert result.search_queries[0].query == "pyromancy tome merchant"
    first, second = (call.args[1] for call in request.call_args_list)
    assert first["plan_feedback"] is None
    assert "absent from the question context" in second["plan_feedback"]["error"]
    assert second["plan_feedback"]["rejected_plan"]["search_queries"][0]["query"] == "pyromancy tome Cornyx"


def test_provider_errors_are_not_hidden_by_repair(context, monkeypatch):
    monkeypatch.setattr(planner, "request_json", Mock(side_effect=GeminiError("quota", 429)))
    with pytest.raises(GeminiError):
        planner.plan_question(None, UNCLEAR)


def test_question_without_any_subject_may_ask_back_without_options(context, monkeypatch):
    monkeypatch.setattr(planner, "request_json", lambda *args: plan(action="clarify", search_queries=[],
        clarifying_question="Bạn đang nói đến vật phẩm nào?", options=[]))
    assert planner.plan_question(None, "Cái đó dùng ở đâu?").action == "clarify"


def test_plan_does_not_accept_more_than_three_queries():
    with pytest.raises(ValueError):
        plan(search_queries=[{"query": "x", "table_name": None, "entity_ids": []}] * 4)


def test_plan_remembers_names_of_offered_entities(context, monkeypatch):
    monkeypatch.setattr(planner, "request_json", lambda *args: plan())
    result = planner.plan_question(None, UNCLEAR)
    assert result.offered_entities == {("npcs", "rosaria"): "Rosaria, Mother of Rebirth",
                                       ("items", "soul"): "Soul of Rosaria"}


def test_descriptive_term_from_another_table_is_not_an_inserted_entity(monkeypatch):
    # C01: "level up" mô tả chức năng; Level thuộc character_stats, không thuộc npcs.
    def find(connection, query, table_name=None):
        return ["Fire", "Fire Keeper"] + (["Level"] if table_name is None else [])

    monkeypatch.setattr(planner, "find_query_names", find)
    search = planner.PlannedSearch(query="Fire Keeper level up function role", table_name="npcs", entity_ids=[])
    assert planner.inserted_names(None, search, {"Fire Keeper"}) == set()


def test_names_inside_other_words_are_not_inserted_entities(monkeypatch):
    # Database tìm chuỗi con: Raw nằm trong "draw", Hollow nằm trong "hollowing".
    monkeypatch.setattr(planner, "find_query_names", lambda *args: ["Hollow", "Raw", "Yoel of Londor"])
    search = planner.PlannedSearch(query="Yoel of Londor draw out true strength hollowing",
                                   table_name=None, entity_ids=[])
    assert planner.inserted_names(None, search, {"Yoel of Londor"}) == set()


@pytest.mark.parametrize("query", ["Karla spells pyromancies dark sorceries teachings", "Karla teaches +5 spells"])
def test_model_cannot_add_variant_conditions(monkeypatch, query):
    # C35: "dark sorceries" bị hiểu là infusion Dark, tra cứu lọc biến thể và trả rỗng.
    monkeypatch.setattr(planner, "find_query_names", lambda connection, text, table_name=None:
                        [name for name in ("Karla", "Dark") if name.lower() in text.lower()])
    context = {"allowed_tables": ["npcs"], "candidates": [{"name": "Karla", "table_name": "npcs", "entity_id": "k"}]}
    draft = plan(search_queries=[{"query": query, "table_name": "npcs", "entity_ids": []}])
    error = planner.plan_error(None, "Cô ấy dạy những loại phép nào?", None, context, ["Karla"], draft)
    assert "variant" in error
