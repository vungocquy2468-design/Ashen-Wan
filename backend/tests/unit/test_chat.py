from unittest.mock import Mock

import pytest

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
