import json
from unittest.mock import Mock

import pytest

from app.rag.agent import loop
from app.rag.agent.loop import AgentRun
from app.rag.agent.tools import FinalAnswer
from app.rag.generator import ModelError
from app.services import chat_service
from app.services import chat_cache
from app.telemetry import chat_measurement, current_metrics


CHUNK = {"chunk_id": "retry-claymore", "table_name": "weapons", "entity_id": "claymore",
         "entity_name": "Claymore", "source_url": "https://example.com/claymore",
         "text": "Claymore deals 255 physical damage."}
ANSWER = {"status": "answer", "answer": "Claymore gây 255 sát thương vật lý [1].",
          "citations": [{"chunk_id": CHUNK["chunk_id"], "quote": "255 physical damage",
                         "text_vi": "Claymore gây 255 sát thương vật lý."}]}


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(chat_service.settings, "chat_cache_enabled", False)
    images = Mock(return_value=[])
    monkeypatch.setattr(chat_service, "images_for_sources", images)
    return images


def install(monkeypatch, finals, *, rounds=3):
    contexts, calls = [], []

    def run(ctx, question, history, *, max_rounds, max_calls):
        # A restarted attempt must not inherit evidence or tool history from the failed run.
        assert not ctx.evidence.items
        contexts.append(ctx)
        calls.append((question, history, max_rounds, max_calls))
        ctx.evidence.items[CHUNK["chunk_id"]] = dict(CHUNK)
        return AgentRun(FinalAnswer.model_validate(next(finals)), ctx.evidence, rounds, ["search(...)"])

    monkeypatch.setattr(chat_service, "run_agent", run)
    return contexts, calls


@pytest.mark.parametrize("failed,reason", [
    ({"status": "insufficient", "answer": "unsupported private claim"}, "no_sources"),
    ({"status": "answer", "answer": "unsupported private claim"}, "invalid_citation"),
    ({"status": "answer", "answer": "unsupported private claim [1]",
      "citations": [{"chunk_id": CHUNK["chunk_id"], "quote": "999 physical damage"}]}, "invalid_citation"),
    ({**ANSWER, "answer": "https://example.com/removed"}, "no_sources"),
])
def test_restarts_once_with_fresh_evidence_and_returns_only_checked_second_answer(setup, monkeypatch, failed, reason):
    contexts, calls = install(monkeypatch, iter([failed, ANSWER]))
    response = chat_service.answer_question(None, None, "Claymore?", history=[{"question": "Q", "answer": "A"}])
    assert len(calls) == 2 and contexts[0] is not contexts[1]
    assert contexts[0].restart_reason is None
    assert contexts[1].restart_reason == reason
    assert calls[0] == calls[1] == ("Claymore?", [{"question": "Q", "answer": "A"}], 3, 4)
    assert response.answer == ANSWER["answer"] and len(response.sources) == 1
    assert response.requests == 6 and response.steps == ["search(...)", "search(...)"]
    assert not response.insufficient_evidence and not response.needs_clarification
    assert not response.unverified and response.warnings == []
    assert "private" not in response.model_dump_json()
    setup.assert_called_once()


@pytest.mark.parametrize("status", ["insufficient", "answer"])
def test_second_failure_stops_and_asks_for_more_detail_without_showing_model_claim(setup, monkeypatch, status):
    _, calls = install(monkeypatch, iter([{"status": status, "answer": "unsupported private claim"}] * 2))
    response = chat_service.answer_question(None, None, "Unknown item?")
    assert len(calls) == 2 and response.requests == 6
    assert response.insufficient_evidence and response.needs_clarification
    assert response.unverified == (status == "answer")
    assert response.sources == [] and response.stats == [] and response.images == []
    assert response.answer and "private" not in response.model_dump_json()
    setup.assert_not_called()


@pytest.mark.parametrize("final", [ANSWER, {"status": "direct", "answer": "Tôi là Ashen Wan."},
                                  {"status": "clarify", "answer": "Bạn đang hỏi về vật phẩm nào?"}])
def test_valid_answer_greeting_and_explicit_clarification_do_not_restart(setup, monkeypatch, final):
    _, calls = install(monkeypatch, iter([final]), rounds=1)
    response = chat_service.answer_question(None, None, "Question?")
    assert len(calls) == 1 and response.requests == 1
    assert response.answer == final["answer"]


@pytest.mark.parametrize("status", [429, 502, 503, 504])
def test_provider_error_does_not_restart_the_entire_question(setup, monkeypatch, status):
    run = Mock(side_effect=ModelError("provider unavailable", status))
    monkeypatch.setattr(chat_service, "run_agent", run)
    with pytest.raises(ModelError) as error:
        chat_service.answer_question(None, None, "Claymore?")
    assert error.value.status_code == status
    run.assert_called_once()


def test_only_the_successful_second_answer_is_cached_and_hit_skips_both_runs(setup, monkeypatch):
    values = {}
    monkeypatch.setattr(chat_service.settings, "chat_cache_enabled", True)
    monkeypatch.setattr(chat_cache.store, "read", values.get)
    monkeypatch.setattr(chat_cache.store, "write", lambda key, value, ttl: values.__setitem__(key, value))
    answer = {**ANSWER, "source_translations": [{"chunk_id": CHUNK["chunk_id"],
                                               "text_vi": "Claymore gây 255 sát thương vật lý."}]}
    _, calls = install(monkeypatch, iter([{"status": "insufficient", "answer": "unsupported private claim"}, answer]))
    first = chat_service.answer_question(None, None, "Claymore?")
    second = chat_service.answer_question(None, None, "Claymore?")
    assert len(calls) == 2 and len(values) == 1 and first.requests == 6
    assert "private" not in next(iter(values.values()))
    assert second.cache_hit and second.requests == second.http_requests == 0 and second.steps == []
    assert second.answer == first.answer and second.sources == first.sources


def test_failed_second_answer_is_not_cached(setup, monkeypatch):
    values = {}
    monkeypatch.setattr(chat_service.settings, "chat_cache_enabled", True)
    monkeypatch.setattr(chat_cache.store, "read", values.get)
    monkeypatch.setattr(chat_cache.store, "write", lambda key, value, ttl: values.__setitem__(key, value))
    _, calls = install(monkeypatch, iter([{"status": "insufficient", "answer": "unsupported private claim"}] * 4))
    for _ in range(2):
        response = chat_service.answer_question(None, None, "Unknown?")
        assert response.needs_clarification and response.requests == 6 and not response.cache_hit
    assert values == {} and len(calls) == 4


def test_referenced_missing_quote_fails_closed_with_only_one_restart(setup, monkeypatch):
    broken = {**ANSWER, "answer": "Claymore 255 [1]. private assertion [2].",
              "citations": [*ANSWER["citations"], {"chunk_id": CHUNK["chunk_id"], "quote": "bad quote"}]}
    contexts, calls = install(monkeypatch, iter([broken, broken]))
    response = chat_service.answer_question(None, None, "Claymore?")
    assert response.requests == 6 and len(calls) == 2 and contexts[1].restart_reason == "invalid_citation"
    assert response.unverified and response.needs_clarification and not response.sources
    assert "private" not in response.model_dump_json()
    setup.assert_not_called()


@pytest.mark.parametrize("answer", [
    {**ANSWER, "answer": "Claymore 255 [1]. Cần 99 STR."},
    {**ANSWER, "answer": "Claymore 255."},
    {**ANSWER, "citations": [{**ANSWER["citations"][0], "text_vi": CHUNK["text"]}]},
])
def test_quality_warnings_disable_cache_without_extra_turns(setup, monkeypatch, answer):
    _, calls = install(monkeypatch, iter([answer]), rounds=2)
    response = chat_service.answer_question(None, None, "Claymore?")
    assert response.requests == 2 and len(calls) == 1 and response.warnings
    assert not chat_cache.cacheable(response)


def test_real_agent_loop_keeps_three_rounds_per_attempt_and_accumulates_total_metrics(setup, monkeypatch):
    monkeypatch.setattr(loop, "agent_setup", lambda connection, rounds: ("unchanged prompt", loop.DECLARATIONS))
    requests, contexts, prompts = [], [], []
    finals = iter([{"status": "insufficient", "answer": "No evidence."}, ANSWER])

    def call_agent(prompt, inputs, declarations, allowed):
        prompts.append(prompt)
        requests.append((list(inputs), list(allowed)))
        current_metrics().http_requests += 1
        turn = (len(requests) - 1) % 3 + 1
        if turn == 3:
            return [{"type": "function_call", "name": "final_answer", "call_id": str(len(requests)),
                     "arguments": json.dumps(next(finals))}]
        return [{"type": "function_call", "name": "search", "call_id": str(len(requests)),
                 "arguments": '{"query":"Claymore"}'}]

    def tool(ctx, name, arguments):
        contexts.append(ctx)
        ctx.evidence.items[CHUNK["chunk_id"]] = dict(CHUNK)
        return {"results": [CHUNK]}

    monkeypatch.setattr(loop, "call_agent", call_agent)
    monkeypatch.setattr(loop, "run_tool", tool)
    with chat_measurement() as metrics:
        response = chat_service.answer_question(None, None, "Claymore?")
        assert metrics.agent_rounds == response.requests == 6
        assert metrics.agent_attempts == 2
        assert metrics.http_requests == response.http_requests == 6
        assert metrics.tool_calls == 4
    assert len(requests[0][0]) == len(requests[3][0]) == 1
    assert requests[0][0] == requests[3][0]
    assert prompts[0] == "unchanged prompt" and "Change lookup strategy" in prompts[3]
    assert "Claymore" not in prompts[3] and "No evidence." not in prompts[3]
    assert requests[2][1] == requests[5][1] == ["final_answer"]
    assert contexts[0] is contexts[1] and contexts[2] is contexts[3] and contexts[0] is not contexts[2]
    assert response.answer == ANSWER["answer"]
