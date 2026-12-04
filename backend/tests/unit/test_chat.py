import pytest

from app.rag.agent.loop import AgentRun
from app.rag.agent.tools import Evidence, FinalAnswer
from app.services import chat_service
from app.services.chat_service import UNVERIFIED, answer_question

CHUNK = {"chunk_id": "chunk-claymore", "table_name": "weapons_upgrades", "entity_id": "claymore",
         "entity_name": "Claymore", "source_url": "https://example.com/claymore",
         "text": "Entity: Claymore | Content: physical_damage: 255"}
STAT = {"entity": "Claymore", "table": "weapons_upgrades", "level": "+10", "infusion": "Heavy",
        "attributes": {"Physical": "255"}, "source_url": "https://example.com/claymore"}


@pytest.fixture
def agent(monkeypatch):
    """Thay vòng lặp agent bằng kết quả cố định; ghi lại tham số service truyền vào."""
    calls = []
    monkeypatch.setattr(chat_service.settings, "chat_cache_enabled", False)
    monkeypatch.setattr(chat_service, "images_for_sources", lambda connection, sources: [])

    def install(final, requests=2):
        evidence = Evidence(items={CHUNK["chunk_id"]: CHUNK}, stats={"weapons_upgrades:claymore": STAT})

        def fake(ctx, question, history, *, max_rounds, max_calls):
            calls.append({"ctx": ctx, "question": question, "history": history, "max_rounds": max_rounds})
            return AgentRun(FinalAnswer.model_validate(final), evidence, requests, ["get_variant(...)"])

        monkeypatch.setattr(chat_service, "run_agent", fake)

    return install, calls


def ask(**kwargs):
    return answer_question(None, None, "Claymore Heavy +10?", **kwargs)


def test_answer_has_checked_sources_stats_and_request_count(agent):
    install, calls = agent
    install({"status": "answer", "answer": "Claymore có 255 [1].", "stat_ids": ["weapons_upgrades:claymore"],
             "citations": [{"chunk_id": "chunk-claymore", "quote": "physical_damage: 255"}]})
    response = ask(table_name="weapons_upgrades")
    assert response.answer == "Claymore có 255 [1]." and not response.insufficient_evidence
    assert [source.entity_name for source in response.sources] == ["Claymore"] and response.sources[0].id == 1
    assert response.stats[0].attributes == {"Physical": "255"}
    assert response.mode == "agentic" and response.requests == 2 and response.steps == ["get_variant(...)"]
    assert calls[0]["ctx"].table_name == "weapons_upgrades"
    assert calls[0]["max_rounds"] == chat_service.settings.agent_max_rounds


def test_answer_without_any_matching_quote_is_marked_unverified(agent):
    install, _ = agent
    # Viết tắt tên trường (Str thay cho strength_requirement) như lỗi thật với Uchigatana.
    install({"status": "answer", "answer": "Claymore có 999 [1].",
             "citations": [{"chunk_id": "chunk-claymore", "quote": "Phys: 255"}]})
    response = ask()
    assert response.insufficient_evidence and response.unverified
    assert response.answer == UNVERIFIED and response.sources == []
    assert "(1)" in response.warnings[0]


def test_response_keeps_original_and_vietnamese_source_with_the_same_round_count(agent):
    install, _ = agent
    install({"status": "answer", "answer": "Claymore có 255 [1].",
             "citations": [{"chunk_id": "chunk-claymore", "quote": "physical_damage: 255"}],
             "source_translations": [{"chunk_id": "chunk-claymore", "text_vi": "Claymore: sát thương vật lý 255."}]})
    response = ask()
    assert response.sources[0].text == CHUNK["text"]
    assert response.sources[0].text_vi == "Claymore: sát thương vật lý 255."
    assert response.requests == 2


def test_answer_without_citations_is_unverified(agent):
    install, _ = agent
    install({"status": "answer", "answer": "Claymore có 255."})
    response = ask()
    assert response.unverified and response.answer == UNVERIFIED


def test_direct_and_clarify_and_insufficient_statuses(agent):
    install, _ = agent
    install({"status": "direct", "answer": "Tôi là Ashen Wan."}, requests=1)
    direct = ask()
    assert direct.answer == "Tôi là Ashen Wan." and not direct.insufficient_evidence and direct.requests == 1
    install({"status": "clarify", "answer": "Bạn hỏi về vật phẩm nào?"})
    assert ask().needs_clarification
    install({"status": "insufficient", "answer": "Dữ liệu không nói Fire Keeper thích ăn gì."})
    refused = ask()
    assert refused.insufficient_evidence and refused.answer == chat_service.INSUFFICIENT
    assert refused.needs_clarification
    assert not refused.unverified


def test_history_is_trimmed_to_two_turns_with_short_answers(agent):
    install, calls = agent
    install({"status": "direct", "answer": "Ok"})
    history = [{"question": f"Q{index}", "answer": "x" * 5000} for index in range(3)]
    ask(history=history)
    sent = calls[0]["history"]
    assert [turn["question"] for turn in sent] == ["Q1", "Q2"]
    assert len(sent[0]["answer"]) == chat_service.MAX_HISTORY_ANSWER_CHARS


def test_response_shows_short_citations_and_keeps_source_metadata(agent, monkeypatch):
    install, _ = agent
    chunk_id = "a" * 64
    monkeypatch.setitem(CHUNK, "chunk_id", chunk_id)
    install({"status": "answer", "answer": f"Claymore có 255 [{chunk_id}].",
             "citations": [{"chunk_id": chunk_id, "quote": "physical_damage: 255"}]})
    response = ask()
    assert response.answer == "Claymore có 255 [1]." and chunk_id not in response.answer
    assert response.sources[0].id == 1 and response.sources[0].chunk_id == chunk_id
    assert response.requests == 2 and not response.unverified
