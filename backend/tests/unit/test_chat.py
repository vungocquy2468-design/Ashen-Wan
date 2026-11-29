from unittest.mock import Mock

import pytest

from app.rag.generator import GeneratedAnswer, GeminiError
from app.rag.query_planner import QueryPlan
from app.services import chat_service


def evidence():
    return {"chunk_id": "chunk-1", "entity_name": "Sword", "entity_id": "sword-1",
            "table_name": "weapons_upgrades", "level": "+10", "infusion": "Heavy",
            "text": "physical_damage: 190", "source_url": "https://example.com/sword"}


def draft(answer="Damage is 190 [1].", citations=None, insufficient=False):
    return GeneratedAnswer(answer=answer, citations=[1] if citations is None else citations,
                           insufficient_evidence=insufficient)


@pytest.fixture
def dependencies(monkeypatch):
    retrieve = Mock(return_value={"items": [evidence()], "mode": "structured", "warnings": []})
    generate = Mock(return_value=draft())
    monkeypatch.setattr(chat_service, "retrieve", retrieve)
    monkeypatch.setattr(chat_service, "generate", generate)
    monkeypatch.setattr(chat_service, "plan_question", lambda *args: None)
    return retrieve, generate


def test_answer_uses_existing_retriever_and_backend_sources(dependencies):
    retrieve, generate = dependencies
    result = chat_service.answer_question(None, None, "Sword Heavy +10?", 3, "weapons_upgrades")
    retrieve.assert_called_once_with(None, None, "Sword Heavy +10?", 3, "weapons_upgrades")
    assert result.answer == "Damage is 190 [1]."
    assert not result.insufficient_evidence
    assert result.sources[0].source_url == "https://example.com/sword"
    assert result.sources[0].chunk_id == "chunk-1"
    query, context = generate.call_args.args
    assert query == "Sword Heavy +10?"
    assert context[0]["id"] == 1 and "190" in context[0]["text"]
    assert "source_url" not in context[0]


def test_no_evidence_or_no_source_skips_gemini(dependencies):
    retrieve, generate = dependencies
    for items in ([], [{**evidence(), "source_url": ""}], [{**evidence(), "text": ""}]):
        retrieve.return_value = {"items": items, "mode": "structured", "warnings": ["No exact variant"]}
        result = chat_service.answer_question(None, None, "Sword +99")
        assert result.insufficient_evidence and not result.sources
        assert result.warnings == ["No exact variant"]
    generate.assert_not_called()


def test_gemini_can_report_insufficient_evidence(dependencies):
    _, generate = dependencies
    generate.return_value = draft("Cannot answer", [], True)
    result = chat_service.answer_question(None, None, "Unknown detail")
    assert result.insufficient_evidence and not result.sources


def test_ambiguous_name_is_answered_for_each_entity_without_asking(dependencies):
    retrieve, generate = dependencies
    npc = {**evidence(), "chunk_id": "npc", "entity_name": "Rosaria, Mother of Rebirth", "table_name": "npcs"}
    soul = {**evidence(), "chunk_id": "soul", "entity_name": "Soul of Rosaria", "table_name": "items"}
    retrieve.return_value = {"items": [npc, soul], "mode": "structured",
                             "warnings": ["Ambiguous name; evidence covers: Rosaria, Mother of Rebirth; Soul of Rosaria"]}
    generate.return_value = draft("NPC [1]; item [2].", [1, 2])
    result = chat_service.answer_question(None, None, "Rosaria")
    assert not result.needs_clarification and not result.insufficient_evidence
    assert [source.entity_name for source in result.sources] == ["Rosaria, Mother of Rebirth", "Soul of Rosaria"]


@pytest.mark.parametrize("answer,citations", [
    ("Answer [9].", [9]), ("Answer [1].", []),
    ("Answer [2].", [1]), ("Answer [1]. https://invented.example", [1]),
    ("Answer [1, 9].", [1]),
])
def test_invented_or_missing_citations_are_rejected(dependencies, answer, citations):
    _, generate = dependencies
    generate.return_value = draft(answer, citations)
    with pytest.raises(GeminiError):
        chat_service.answer_question(None, None, "Question")


def test_context_is_bounded(dependencies):
    retrieve, generate = dependencies
    retrieve.return_value["items"] = [{**evidence(), "text": "x" * 20000}]
    chat_service.answer_question(None, None, "Question")
    assert len(generate.call_args.args[1][0]["text"]) == 8000


@pytest.mark.parametrize("answer", ["Damage is 190.", "Damage is 190 [1, 2]."])
def test_backend_formats_valid_citations_from_json(dependencies, answer):
    retrieve, generate = dependencies
    retrieve.return_value["items"] = [evidence(), {**evidence(), "chunk_id": "chunk-2"}]
    generate.return_value = draft(answer, [1, 2])
    result = chat_service.answer_question(None, None, "Question")
    assert "[1]" in result.answer and "[2]" in result.answer
    assert "[1, 2]" not in result.answer
    assert [source.id for source in result.sources] == [1, 2]


def planned(**changes):
    return QueryPlan(**{"action": "retrieve", "resolved_question": "Two questions",
        "search_queries": [{"query": "first", "table_name": None, "entity_ids": []},
                           {"query": "second", "table_name": None, "entity_ids": []}],
        "clarifying_question": None, "options": [], "reason": "Two requests", **changes})


def test_planner_can_ask_before_retrieval_or_answering(dependencies, monkeypatch):
    retrieve, generate = dependencies
    monkeypatch.setattr(chat_service, "plan_question", lambda *args: planned(action="clarify", search_queries=[],
        clarifying_question="Bạn đang nói đến vật phẩm nào?"))
    result = chat_service.answer_question(None, None, "Cái đó dùng ở đâu?")
    assert result.needs_clarification and "vật phẩm nào" in result.answer
    retrieve.assert_not_called()
    generate.assert_not_called()


def test_planned_queries_are_interleaved_deduplicated_and_keep_original_question(dependencies, monkeypatch):
    retrieve, generate = dependencies
    monkeypatch.setattr(chat_service, "plan_question", lambda *args: planned())
    retrieve.side_effect = [
        {"items": [evidence(), {**evidence(), "chunk_id": "a2"}], "mode": "structured", "warnings": []},
        {"items": [{**evidence(), "chunk_id": "b1"}, evidence()], "mode": "semantic", "warnings": []},
        {"items": [{**evidence(), "chunk_id": "orig"}], "mode": "semantic", "warnings": []}]
    generate.return_value = draft("Both claims [1] [2].", [1, 2])
    chat_service.answer_question(None, None, "Original wording", 3)
    assert [call.args[2] for call in retrieve.call_args_list] == ["first", "second", "Original wording"]
    assert generate.call_args.args[0] == "Original wording"
    assert len(generate.call_args.args[1]) == 3


def test_original_question_evidence_backs_up_planned_queries(dependencies, monkeypatch):
    # C59: planner đoán Estus Shard; tra cứu câu gốc vẫn đưa Undead Bone Shard vào bằng chứng.
    retrieve, generate = dependencies
    monkeypatch.setattr(chat_service, "plan_question", lambda *args: planned(search_queries=[
        {"query": "Estus Shard burn bonfire", "table_name": "items", "entity_ids": []}]))
    guess = [{**evidence(), "chunk_id": f"s{index}", "entity_name": "Estus Shard"} for index in range(5)]
    retrieve.side_effect = [{"items": guess, "mode": "hybrid", "warnings": []},
                            {"items": [{**evidence(), "chunk_id": "bone", "entity_name": "Undead Bone Shard"}],
                             "mode": "hybrid", "warnings": []}]
    chat_service.answer_question(None, None, "What can be burned at the bonfire to increase the level of Estus Flasks?")
    assert retrieve.call_args_list[1].args[2:] == ("What can be burned at the bonfire to increase the level of Estus Flasks?", 5, None)
    names = [item["entity_name"] for item in generate.call_args.args[1]]
    assert names[:2] == ["Estus Shard", "Undead Bone Shard"] and len(names) == 5


@pytest.mark.parametrize("backup", [
    {"items": [], "mode": "structured", "warnings": [], "needs_clarification": True,
     "clarification_options": [{"name": "Other", "table_name": "npcs"}]},
    {"items": [{**evidence(), "chunk_id": "warned"}], "mode": "structured", "warnings": ["No exact variant found"]},
])
def test_original_question_backup_never_overrides_the_plan(dependencies, monkeypatch, backup):
    retrieve, generate = dependencies
    monkeypatch.setattr(chat_service, "plan_question", lambda *args: planned(search_queries=[
        {"query": "first", "table_name": None, "entity_ids": []}]))
    retrieve.side_effect = [{"items": [evidence()], "mode": "structured", "warnings": []}, backup]
    result = chat_service.answer_question(None, None, "Question")
    assert not result.needs_clarification and result.warnings == []
    assert [source.chunk_id for source in result.sources] == ["chunk-1"]


def offered(plan, *keys):
    plan.offered_entities = frozenset(keys)
    return plan


def test_entity_ids_from_plan_drop_other_offered_identities(dependencies, monkeypatch):
    # Planner đã thấy sword-1 trong candidates nhưng chọn thực thể khác: loại sword-1.
    _, generate = dependencies
    monkeypatch.setattr(chat_service, "plan_question", lambda *args: offered(planned(search_queries=[
        {"query": "first", "table_name": "weapons_upgrades", "entity_ids": ["different-id"]}]),
        ("weapons_upgrades", "sword-1"), ("weapons_upgrades", "different-id")))
    result = chat_service.answer_question(None, None, "Question")
    assert result.insufficient_evidence and result.sources == []
    generate.assert_not_called()


def test_entity_lock_keeps_answers_the_planner_did_not_know(dependencies, monkeypatch):
    # C59: khóa vào Estus Flask (ngữ cảnh) không được loại Undead Bone Shard (đáp án).
    retrieve, generate = dependencies
    flask = {**evidence(), "chunk_id": "flask", "entity_name": "Estus Flask", "entity_id": "flask", "table_name": "items"}
    shard = {**evidence(), "chunk_id": "bone", "entity_name": "Undead Bone Shard", "entity_id": "bone", "table_name": "items"}
    other = {**evidence(), "chunk_id": "estus-shard", "entity_name": "Estus Shard", "entity_id": "estus-shard", "table_name": "items"}
    retrieve.return_value = {"items": [flask, other, shard], "mode": "hybrid", "warnings": []}
    monkeypatch.setattr(chat_service, "plan_question", lambda *args: offered(planned(search_queries=[
        {"query": "Estus Flask burn bonfire", "table_name": "items", "entity_ids": ["flask"]}]),
        ("items", "flask"), ("items", "estus-shard")))
    generate.return_value = draft("Undead Bone Shard [2].", [2])
    result = chat_service.answer_question(None, None, "What can be burned to increase the level of Estus Flasks?")
    assert [item["entity_name"] for item in generate.call_args.args[1]] == ["Estus Flask", "Undead Bone Shard"]
    assert result.sources[0].entity_name == "Undead Bone Shard"


def test_entity_lock_keeps_identities_named_in_question(dependencies, monkeypatch):
    # C72: người dùng nêu "Seeker of the Spurned"; planner chỉ khóa Alva vẫn không được loại lore đó.
    retrieve, generate = dependencies
    lore = {**evidence(), "chunk_id": "lore", "entity_name": "Seeker of the Spurned", "entity_id": "seeker", "table_name": "npcs"}
    alva = {**evidence(), "chunk_id": "alva", "entity_name": "Alva, Seeker of the Spurned", "entity_id": "alva", "table_name": "npcs"}
    retrieve.return_value = {"items": [lore, alva], "mode": "hybrid", "warnings": []}
    monkeypatch.setattr(chat_service, "plan_question", lambda *args: offered(planned(search_queries=[
        {"query": "Alva lore", "table_name": "npcs", "entity_ids": ["alva"]}]), ("npcs", "alva"), ("npcs", "seeker")))
    chat_service.answer_question(None, None, "Câu chuyện của Alva, Seeker of the Spurned là gì?")
    assert [item["entity_name"] for item in generate.call_args.args[1]] == ["Seeker of the Spurned", "Alva, Seeker of the Spurned"]


def test_locked_entity_name_is_added_to_planned_query(dependencies, monkeypatch):
    # C33: planner viết "Rosaria Mother of Rebirth ... pale tongue" (mất dấu phẩy); "pale" lại khớp
    # Londor Pale Shade. Thêm tên đầy đủ đã khóa để tra cứu không hỏi lại điều planner đã chọn.
    retrieve, _ = dependencies
    plan = planned(search_queries=[
        {"query": "Rosaria Mother of Rebirth reallocate stats pale tongue", "table_name": "npcs", "entity_ids": ["rosaria"]},
        {"query": "Karla spells", "table_name": "npcs", "entity_ids": ["karla"]}])
    plan.offered_entities = {("npcs", "rosaria"): "Rosaria, Mother of Rebirth", ("npcs", "karla"): "Karla"}
    monkeypatch.setattr(chat_service, "plan_question", lambda *args: plan)
    chat_service.answer_question(None, None, "bà Rosaria đổi chỉ số được không?")
    queries = [call.args[2] for call in retrieve.call_args_list]
    assert queries[:2] == ["Rosaria, Mother of Rebirth: Rosaria Mother of Rebirth reallocate stats pale tongue", "Karla spells"]
