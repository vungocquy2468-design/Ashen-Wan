from contextlib import nullcontext
from unittest.mock import Mock

import pytest

from app.rag.agent import loop
from app.rag.agent.tools import ToolContext
from app.rag.generator import GeminiError
from app.telemetry import chat_measurement

FINAL = {"status": "answer", "answer": "Damage is 255 [1].",
         "citations": [{"chunk_id": "chunk-0001", "quote": "physical_damage: 255"}]}


def call(name, arguments, call_id="c1"):
    return {"type": "function_call", "id": call_id, "name": name, "arguments": arguments}


@pytest.fixture
def agent(monkeypatch):
    """Gemini giả: mỗi lượt trả danh sách step kế tiếp; ghi lại allowed và input của từng request."""
    monkeypatch.setattr(loop, "system_prompt", lambda connection, rounds: "System")
    requests = []

    def install(*turns):
        replies = iter(turns)

        def fake(prompt, inputs, tools, allowed):
            requests.append({"inputs": list(inputs), "allowed": list(allowed)})
            return next(replies)

        monkeypatch.setattr(loop, "call_agent", fake)

    connection = Mock()
    connection.begin_nested.return_value = nullcontext()
    return install, requests, ToolContext(connection=connection)


def test_small_talk_finishes_in_one_request(agent):
    install, requests, ctx = agent
    install([call("final_answer", {"status": "direct", "answer": "Tôi là Ashen Wan."})])
    run = loop.run_agent(ctx, "Bạn là ai?", [], max_rounds=3, max_calls=4)
    assert run.requests == 1 and run.final.status == "direct"
    assert "final_answer" in requests[0]["allowed"] and len(requests[0]["allowed"]) > 1


def test_tool_results_and_model_steps_are_sent_back_then_answer(agent, monkeypatch):
    install, requests, ctx = agent
    monkeypatch.setattr(loop, "run_tool", Mock(return_value={"found": True}))
    thought = {"type": "thought", "signature": "sig"}
    install([thought, call("find_entity", {"name": "Claymore"})], [call("final_answer", FINAL, "c2")])
    run = loop.run_agent(ctx, "Claymore?", [{"question": "Hi", "answer": "Hello"}], max_rounds=3, max_calls=4)
    assert run.requests == 2 and run.steps[0] == "find_entity(name='Claymore')"
    second = requests[1]["inputs"]
    assert second[0]["type"] == "user_input" and '"history"' in second[0]["content"][0]["text"]
    assert second[1] == thought  # Gửi lại nguyên văn (thought signature) cho Gemini 3.
    result = second[3]
    assert result["type"] == "function_result" and result["call_id"] == "c1"
    assert '"turns_left": 2' in result["result"][0]["text"]


def test_metrics_separate_agent_turns_from_tools_and_http(agent, monkeypatch):
    install, _, ctx = agent
    monkeypatch.setattr(loop, "run_tool", Mock(return_value={"found": True}))
    install([call("find_entity", {"name": "Claymore"}), call("search", {"query": "Claymore"})],
            [call("final_answer", FINAL)])
    with chat_measurement() as metrics:
        loop.run_agent(ctx, "Claymore?", [], max_rounds=3, max_calls=4)
    assert metrics.agent_rounds == 2 and metrics.tool_calls == 2
    assert metrics.http_requests == 0  # Model mocked here; no HTTP sent.
    assert metrics.stage_ms["gemini_turn"] >= 0 and metrics.stage_ms["tool"] >= 0


def test_last_turn_only_allows_final_answer(agent, monkeypatch):
    install, requests, ctx = agent
    monkeypatch.setattr(loop, "run_tool", Mock(return_value={"found": False}))
    install([call("search", {"query": "a b"})], [call("search", {"query": "c d"})], [call("final_answer", FINAL)])
    run = loop.run_agent(ctx, "?", [], max_rounds=3, max_calls=4)
    assert run.requests == 3
    assert [request["allowed"] == ["final_answer"] for request in requests] == [False, False, True]


def test_calls_beyond_the_per_turn_limit_are_answered_but_not_run(agent, monkeypatch):
    install, requests, ctx = agent
    runner = Mock(return_value={"found": True})
    monkeypatch.setattr(loop, "run_tool", runner)
    install([call("search", {"query": f"q{i}"}, f"c{i}") for i in range(3)], [call("final_answer", FINAL)])
    loop.run_agent(ctx, "?", [], max_rounds=3, max_calls=2)
    assert runner.call_count == 2
    results = [step for step in requests[1]["inputs"] if step["type"] == "function_result"]
    assert len(results) == 3 and "Skipped" in results[2]["result"][0]["text"]


@pytest.mark.parametrize("turn", [[{"type": "model_output", "content": []}],
                                  [call("final_answer", {"status": "answer"})]])
def test_missing_or_invalid_final_answer_is_an_error(agent, turn):
    install, _, ctx = agent
    install(turn)
    with pytest.raises(GeminiError):
        loop.run_agent(ctx, "?", [], max_rounds=3, max_calls=4)


@pytest.mark.parametrize("rounds", [0, 4, 6])
def test_round_budget_cannot_exceed_three_or_be_zero(agent, rounds):
    install, requests, ctx = agent
    install()
    with pytest.raises(ValueError, match="between 1 and 3"):
        loop.run_agent(ctx, "?", [], max_rounds=rounds, max_calls=4)
    assert requests == []
