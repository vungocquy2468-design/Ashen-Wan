from contextlib import nullcontext
import json
import logging
from unittest.mock import Mock

import pytest

from app.rag.agent import loop
from app.rag.agent.tools import ToolContext
from app.rag.generator import ModelError
from app.telemetry import chat_measurement

FINAL = {"status": "answer", "answer": "Damage is 255 [1].",
         "citations": [{"chunk_id": "chunk-0001", "quote": "physical_damage: 255"}]}


def call(name, arguments, call_id="c1"):
    return {"type": "function_call", "id": "fc_" + call_id, "call_id": call_id,
            "name": name, "arguments": json.dumps(arguments)}


@pytest.fixture
def agent(monkeypatch):
    """Model giả: mỗi lượt trả danh sách step kế tiếp; ghi lại allowed và input của từng request."""
    monkeypatch.setattr(loop, "agent_setup", lambda connection, rounds: ("System", loop.DECLARATIONS))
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
    thought = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "opaque"}
    install([thought, call("find_entity", {"name": "Claymore"})], [call("final_answer", FINAL, "c2")])
    run = loop.run_agent(ctx, "Claymore?", [{"question": "Hi", "answer": "Hello"}], max_rounds=3, max_calls=4)
    assert run.requests == 2 and run.steps[0] == "find_entity(name='Claymore')"
    second = requests[1]["inputs"]
    assert second[0]["role"] == "user" and '"history"' in second[0]["content"]
    assert second[1] == thought  # Replay encrypted reasoning unchanged.
    result = second[3]
    assert result["type"] == "function_call_output" and result["call_id"] == "c1"
    assert '"turns_left": 2' in result["output"]


def test_metrics_separate_agent_turns_from_tools_and_http(agent, monkeypatch):
    install, _, ctx = agent
    monkeypatch.setattr(loop, "run_tool", Mock(return_value={"found": True}))
    install([call("find_entity", {"name": "Claymore"}), call("search", {"query": "Claymore"})],
            [call("final_answer", FINAL)])
    with chat_measurement() as metrics:
        loop.run_agent(ctx, "Claymore?", [], max_rounds=3, max_calls=4)
    assert metrics.agent_rounds == 2 and metrics.tool_calls == 2
    assert metrics.http_requests == 0  # Model mocked here; no HTTP sent.
    assert metrics.stage_ms["llm_turn"] >= 0 and metrics.stage_ms["tool"] >= 0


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
    results = [step for step in requests[1]["inputs"] if step.get("type") == "function_call_output"]
    assert len(results) == 3 and "Skipped" in results[2]["output"]


def test_reuse_exact_evidence_within_one_run_keeps_slots_for_new_lookups(agent, monkeypatch):
    install, requests, ctx = agent
    runner = Mock(return_value={"evidence": [{"chunk_id": "x", "source_text": "proof"}]})
    monkeypatch.setattr(loop, "run_tool", runner)
    query = {"query": "critical attacks", "table": "rings"}
    install([call("search", query, "a"), call("search", dict(reversed(query.items())), "b"),
             call("search", {**query, "table": "weapons"}, "c")],
            [call("search", query, "d"), call("get_entity", {"name": "Quartz"}, "e")],
            [call("final_answer", FINAL, "f")])
    with chat_measurement() as metrics:
        run = loop.run_agent(ctx, "?", [], max_rounds=3, max_calls=2)
    assert run.requests == 3 and runner.call_count == metrics.tool_calls == 3
    assert requests[-1]["allowed"] == ["final_answer"]
    outputs = {s["call_id"]: json.loads(s["output"]) for s in requests[-1]["inputs"]
               if s.get("type") == "function_call_output"}
    assert list(outputs) == list("abcde")
    assert all(outputs[key]["previous_call_id"] == "a" for key in "bd")
    assert all(outputs[key]["evidence"][0]["source_text"] == "proof" for key in "ace")
    install([call("search", query, "g")], [call("final_answer", FINAL)])
    loop.run_agent(ToolContext(ctx.connection), "?", [], max_rounds=3, max_calls=2)
    assert runner.call_count == 4


@pytest.mark.parametrize("first", [{"error": "temporary"}, {"found": False, "evidence": []}])
def test_no_reference_for_failed_or_empty_tool_call(agent, monkeypatch, first):
    install, _, ctx = agent
    runner = Mock(side_effect=[first, {"evidence": [{"chunk_id": "x"}]}])
    monkeypatch.setattr(loop, "run_tool", runner)
    install([call("search", {"query": "abc"})], [call("search", {"query": "abc"}, "b")],
            [call("final_answer", FINAL)])
    assert loop.run_agent(ctx, "?", [], max_rounds=3, max_calls=2).requests == 3
    assert runner.call_count == 2


@pytest.mark.parametrize("turn", [[{"type": "model_output", "content": []}],
                                  [call("final_answer", {"status": "answer"})]])
def test_missing_or_invalid_final_answer_is_an_error(agent, turn):
    install, _, ctx = agent
    install(turn)
    with pytest.raises(ModelError):
        loop.run_agent(ctx, "?", [], max_rounds=3, max_calls=4)


@pytest.mark.parametrize("rounds", [0, 4, 6])
def test_round_budget_cannot_exceed_three_or_be_zero(agent, rounds):
    install, requests, ctx = agent
    install()
    with pytest.raises(ValueError, match="between 1 and 3"):
        loop.run_agent(ctx, "?", [], max_rounds=rounds, max_calls=4)
    assert requests == []


def output_events(caplog):
    return [json.loads(record.message) for record in caplog.records
            if record.name == "ashen_wan.metrics" and json.loads(record.message)["event"] == "agent_output_error"]


def test_missing_tool_call_logs_reason_and_context_without_model_output(agent, monkeypatch, caplog):
    install, requests, ctx = agent
    monkeypatch.setattr(loop, "run_tool", Mock(return_value={"found": True}))
    caplog.set_level(logging.INFO, logger="ashen_wan.metrics")
    install([call("find_entity", {"name": "private-name"})],
            [{"type": "model_output", "content": [{"type": "text", "text": "private-output"}]}])
    with chat_measurement() as metrics:
        metrics.last_model = "fallback-test"
        with pytest.raises(ModelError, match="no tool call") as error:
            loop.run_agent(ctx, "private-question", [], max_rounds=3, max_calls=4)
    [event] = output_events(caplog)
    assert event["reason"] == "no_tool_call" and event["status"] == "error"
    assert event["trace_id"] == metrics.trace_id and event["round"] == 2
    assert event["model"] == "fallback-test" and error.value.status_code == 502
    assert len(requests) == 2 and metrics.tool_calls == 1
    assert "private-" not in json.dumps(event)


@pytest.mark.parametrize("rounds", [1, 2, 3])
def test_invalid_final_logs_safe_field_paths_then_stops(agent, monkeypatch, caplog, rounds):
    install, requests, ctx = agent
    monkeypatch.setattr(loop, "run_tool", Mock(return_value={"found": True}))
    caplog.set_level(logging.INFO, logger="ashen_wan.metrics")
    broken = {"status": "private-status", "answer": "private-answer",
              "citations": [{"chunk_id": "private-chunk", "quote": "", "private-nested-key": "private-value"}],
              "source_translations": [{"chunk_id": "private-chunk", "text_vi": ""}],
              "stat_ids": ["ok", {"private-key": "private-value"}], "private-extra-key": "private-value"}
    install(*([[call("search", {"query": "private-query"})]] * (rounds - 1)),
            [call("final_answer", broken), call("search", {"query": "must-not-run"})])
    with chat_measurement() as metrics:
        metrics.last_model = "primary-test"
        with pytest.raises(ModelError, match="invalid final answer") as error:
            loop.run_agent(ctx, "private-question", [], max_rounds=3, max_calls=4)
    [event] = output_events(caplog)
    assert event["reason"] == "invalid_final_answer" and event["round"] == rounds
    assert event["model"] == "primary-test" and event["trace_id"] == metrics.trace_id
    fields = {item["field"] for item in event["errors"]}
    assert fields == {"status", "citations.0.quote", "citations.0.<extra>",
                      "source_translations.0.text_vi", "stat_ids.1", "<extra>"}
    assert {item["type"] for item in event["errors"]} >= {"literal_error", "string_too_short", "extra_forbidden", "string_type"}
    assert event["error_count"] == len(event["errors"]) == 6
    assert "private-" not in json.dumps(event) and error.value.status_code == 502
    assert len(requests) == rounds and metrics.tool_calls == rounds - 1
    if rounds == 3:
        assert requests[-1]["allowed"] == ["final_answer"]


def test_missing_final_field_is_identified_without_full_validation_message(agent, caplog):
    install, _, ctx = agent
    caplog.set_level(logging.INFO, logger="ashen_wan.metrics")
    install([call("final_answer", {"status": "answer"})])
    with chat_measurement(), pytest.raises(ModelError):
        loop.run_agent(ctx, "?", [], max_rounds=3, max_calls=4)
    [event] = output_events(caplog)
    assert event["errors"] == [{"field": "answer", "type": "missing"}]
    assert event["error_count"] == 1


def test_validation_diagnostics_are_bounded_and_unknown_field_names_are_redacted(agent, caplog):
    install, _, ctx = agent
    caplog.set_level(logging.INFO, logger="ashen_wan.metrics")
    broken = {"status": "direct", "answer": "private-answer",
              **{f"private-field-{i}": "private-value" for i in range(35)}}
    install([call("final_answer", broken)])
    with chat_measurement(), pytest.raises(ModelError):
        loop.run_agent(ctx, "?", [], max_rounds=3, max_calls=4)
    [event] = output_events(caplog)
    assert event["error_count"] == 35 and len(event["errors"]) == 20
    assert all(item == {"field": "<extra>", "type": "extra_forbidden"} for item in event["errors"])
    assert "private-" not in json.dumps(event)


def test_valid_final_does_not_emit_an_output_error(agent, caplog):
    install, _, ctx = agent
    caplog.set_level(logging.INFO, logger="ashen_wan.metrics")
    install([call("final_answer", FINAL)])
    with chat_measurement():
        loop.run_agent(ctx, "?", [], max_rounds=3, max_calls=4)
    assert output_events(caplog) == []
