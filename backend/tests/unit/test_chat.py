from unittest.mock import Mock

import pytest

from app.rag.agent.validator import drop_unsupported
from app.rag.evidence import Gathered
from app.rag.generator import GeneratedAnswer, GeminiError
from app.services import chat_service


def evidence():
    return {"chunk_id": "chunk-1", "entity_name": "Sword", "entity_id": "sword-1",
            "table_name": "weapons_upgrades", "level": "+10", "infusion": "Heavy",
            "text": "physical_damage: 190", "source_url": "https://example.com/sword"}


def draft(answer="Damage is 190 [1].", citations=None, insufficient=False, clarify=False):
    return GeneratedAnswer(answer=answer, citations=[1] if citations is None else citations,
                           insufficient_evidence=insufficient, needs_clarification=clarify)


@pytest.fixture
def dependencies(monkeypatch):
    retrieve = Mock(return_value={"items": [evidence()], "mode": "structured", "warnings": []})
    generate = Mock(return_value=draft())
    monkeypatch.setattr(chat_service, "retrieve", retrieve)
    monkeypatch.setattr(chat_service, "generate", generate)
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


@pytest.mark.parametrize("query", ["Bạn là ai?", "bạn tên gì", "Tên của bạn là gì?", "Mày là ai vậy",
                                   "Who are you?", "What's your name?"])
def test_identity_question_answers_ashen_wan_without_retrieval(dependencies, query):
    retrieve, generate = dependencies
    result = chat_service.answer_question(None, None, query)
    assert "Ashen Wan" in result.answer
    assert not result.insufficient_evidence and not result.sources
    retrieve.assert_not_called()
    generate.assert_not_called()


@pytest.mark.parametrize("query", ["Rosaria là ai?", "Who is Rosaria?", "Ashen Estus Flask là gì?"])
def test_entity_questions_are_not_identity_questions(query):
    assert chat_service.identity_answer(query) is None


HISTORY = [{"question": "Sword là gì?", "answer": "Sword là vũ khí."},
           {"question": "Sword Heavy +10 damage?", "answer": "Damage là 190."}]


def test_follow_up_without_entity_retrieves_with_latest_question(dependencies):
    retrieve, generate = dependencies
    unanchored = {"items": [evidence()], "mode": "semantic", "warnings": []}
    anchored = {"items": [evidence()], "mode": "structured", "warnings": []}
    retrieve.side_effect = [unanchored, anchored]
    chat_service.answer_question(None, None, "Nó nặng bao nhiêu?", history=HISTORY)
    assert retrieve.call_args_list[1].args[2] == "Sword Heavy +10 damage?\nNó nặng bao nhiêu?"
    assert generate.call_args.args[0] == "Nó nặng bao nhiêu?"
    assert generate.call_args.kwargs == {"history": HISTORY, "follow_up_of": "Sword Heavy +10 damage?"}
    generate.assert_called_once()


def test_follow_up_falls_back_to_older_question_then_original(dependencies):
    retrieve, _ = dependencies
    empty = {"items": [], "mode": "structured", "warnings": ["Entity name not found"]}
    retrieve.side_effect = [empty, empty, {"items": [evidence()], "mode": "hybrid", "warnings": []}]
    result = chat_service.answer_question(None, None, "+10 thì sao?", history=HISTORY)
    assert retrieve.call_args_list[2].args[2] == "Sword là gì?\n+10 thì sao?"
    assert result.mode == "hybrid"
    retrieve.side_effect = [empty, empty, empty]
    result = chat_service.answer_question(None, None, "+10 thì sao?", history=HISTORY)
    assert result.insufficient_evidence and result.warnings == ["Entity name not found"]


def test_question_naming_its_own_entity_ignores_history_for_retrieval(dependencies):
    retrieve, _ = dependencies
    chat_service.answer_question(None, None, "Rosaria ở đâu?", history=HISTORY)
    retrieve.assert_called_once()
    # Câu tổng quát (không có từ tiếp nối) mà tìm được bằng chứng ngữ nghĩa thì cũng không ghép lịch sử.
    retrieve.reset_mock()
    retrieve.return_value = {"items": [evidence()], "mode": "semantic", "warnings": []}
    chat_service.answer_question(None, None, "Vũ khí nào mạnh nhất?", history=HISTORY)
    retrieve.assert_called_once()


def test_history_is_trimmed_to_last_two_turns_and_bounded():
    turns = [{"question": f"Q{index}", "answer": "x" * 5000} for index in range(4)]
    recent = chat_service.recent_history(turns)
    assert [turn["question"] for turn in recent] == ["Q2", "Q3"]
    assert all(len(turn["answer"]) == chat_service.MAX_HISTORY_ANSWER_CHARS for turn in recent)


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


def test_each_question_calls_gemini_exactly_once(dependencies):
    retrieve, generate = dependencies
    chat_service.answer_question(None, None, "What can be burned to increase the level of Estus Flasks?")
    retrieve.assert_called_once()
    generate.assert_called_once()


def test_answer_step_can_ask_back_without_sources(dependencies):
    _, generate = dependencies
    generate.return_value = draft("Bạn đang nói đến vật phẩm nào?", [], insufficient=True, clarify=True)
    result = chat_service.answer_question(None, None, "Cái đó dùng ở đâu?")
    assert result.needs_clarification and result.insufficient_evidence
    assert result.answer == "Bạn đang nói đến vật phẩm nào?" and result.sources == []


def stat_row():
    return {"entity": "Sword", "table": "weapons_upgrades", "level": "+10", "infusion": "Heavy",
            "attributes": {"Physical": "190", "Weight": "9.5"}, "source_url": "https://example.com/sword"}


@pytest.fixture
def agentic(monkeypatch, dependencies):
    """gather_evidence giả: planner đã chạy (agentic) và có bảng chỉ số cho Sword."""
    gathered = Gathered([evidence()], {("weapons_upgrades", "sword-1"): stat_row()}, agentic=True)
    monkeypatch.setattr(chat_service, "gather_evidence", Mock(return_value=gathered))
    monkeypatch.setattr(chat_service, "check_answer", lambda connection, answer, cited, question:
                        drop_unsupported(answer, list(cited), cited, question))
    return dependencies


def test_stats_go_to_gemini_and_to_response_as_table(agentic):
    _, generate = agentic
    result = chat_service.answer_question(None, None, "Sword Heavy +10 so với Axe?")
    assert generate.call_args.args[1][0]["stats"] == {"Physical": "190", "Weight": "9.5"}
    assert result.mode == "agentic"
    assert result.stats[0].attributes["Physical"] == "190"
    assert result.stats[0].source_url == "https://example.com/sword"


def test_agentic_answer_drops_sentence_with_number_outside_evidence(agentic):
    _, generate = agentic
    generate.return_value = draft("Sword Heavy +10 có 190 sát thương [1]. Axe có 999 sát thương [1].")
    result = chat_service.answer_question(None, None, "Sword Heavy +10 so với Axe?")
    assert result.answer == "Sword Heavy +10 có 190 sát thương [1]."
    assert result.warnings == [f"{chat_service.DROPPED_NOTE} (1 câu)"]
    assert [source.id for source in result.sources] == [1]


def test_agentic_answer_with_nothing_supported_is_insufficient(agentic):
    _, generate = agentic
    generate.return_value = draft("Axe có 999 sát thương.")
    result = chat_service.answer_question(None, None, "Sword so với Axe?")
    assert result.insufficient_evidence and result.answer == chat_service.INSUFFICIENT and not result.stats


def test_number_from_stats_counts_as_evidence(agentic):
    _, generate = agentic
    # 9.5 chỉ có trong bảng chỉ số, không có trong văn bản chunk.
    generate.return_value = draft("Sword nặng 9.5.")
    result = chat_service.answer_question(None, None, "Sword Heavy +10 so với Axe?")
    assert result.answer == "Sword nặng 9.5. [1]" and not result.warnings
