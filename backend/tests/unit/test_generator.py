import json
from unittest.mock import Mock

import httpx
import pytest
from pydantic import BaseModel, SecretStr

from app.rag import generator


@pytest.fixture
def retry_clock(monkeypatch):
    now, waits = [0.0], []

    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(generator, "monotonic", lambda: now[0], raising=False)
    monkeypatch.setattr(generator, "sleep", sleep, raising=False)
    return now, waits


@pytest.fixture
def gemini(monkeypatch, retry_clock):
    monkeypatch.setattr(generator.settings, "gemini_api_key", SecretStr("test-secret"))
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "")
    requests = []
    original_client = httpx.Client

    def install(handler):
        def respond(request):
            requests.append(request)
            return handler(request)

        monkeypatch.setattr(generator.httpx, "Client", lambda **kwargs: original_client(
            transport=httpx.MockTransport(respond), **kwargs))

    return install, requests


def completed(draft):
    return {"status": "completed", "steps": [
        {"type": "thought", "signature": "not an answer"},
        {"type": "model_output", "content": [{"type": "text", "text": json.dumps(draft)}]},
    ]}


class Answer(BaseModel):
    answer: str


TOOLS = [{"type": "function", "name": "final_answer", "description": "Finish", "parameters": {"type": "object"}}]
CALL = {"type": "function_call", "id": "call-1", "name": "final_answer", "arguments": {"status": "direct"}}


def ask():
    return generator.call_agent("System", [{"type": "user_input", "content": []}], TOOLS, ["final_answer"])


def test_call_agent_forces_allowed_tools_and_returns_steps(gemini, retry_clock):
    install, requests = gemini
    install(lambda request: httpx.Response(200, json={"status": "completed", "steps": [
        {"type": "thought", "signature": "abc"}, CALL]}))
    steps = ask()
    assert steps[-1] == CALL and steps[0]["signature"] == "abc"
    body = json.loads(requests[0].content)
    assert body["store"] is False and body["tools"] == TOOLS
    assert body["generation_config"]["tool_choice"] == {"allowed_tools": {"mode": "any", "tools": ["final_answer"]}}
    assert body["input"] == [{"type": "user_input", "content": []}]
    assert "test-secret" not in str(requests[0].url)
    assert requests[0].headers["x-goog-api-key"] == "test-secret"
    assert body["generation_config"]["max_output_tokens"] == 65536
    assert requests[0].extensions["timeout"]["read"] == 120
    assert len(requests) == 1 and retry_clock[1] == []


def test_request_json_parses_schema_output(gemini):
    install, requests = gemini
    install(lambda request: httpx.Response(200, json=completed({"answer": "Ok"})))
    assert generator.request_json("System", {"question": "Q"}, Answer).answer == "Ok"
    body = json.loads(requests[0].content)
    assert body["response_format"]["mime_type"] == "application/json"
    assert json.loads(body["input"]) == {"question": "Q"}
    assert body["generation_config"]["max_output_tokens"] == 2048
    assert requests[0].extensions["timeout"]["read"] == 30


def test_missing_key_never_calls_google(monkeypatch):
    monkeypatch.setattr(generator.settings, "gemini_api_key", SecretStr(""))
    monkeypatch.setattr(generator.httpx, "Client", lambda **kwargs: pytest.fail("Unexpected network call"))
    with pytest.raises(generator.GeminiError, match="GEMINI_API_KEY"):
        ask()


@pytest.mark.parametrize("code,expected,attempts", [(400, 502, 1), (401, 503, 1), (403, 503, 1),
                                                  (429, 429, 1), (500, 503, 2)])
def test_provider_errors_are_safe_and_only_transient_errors_retry(gemini, code, expected, attempts):
    install, requests = gemini
    install(lambda request: httpx.Response(code, json={"error": {"message": "test-secret private details"}}))
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == expected
    assert "test-secret" not in str(caught.value)
    assert "private" not in str(caught.value)
    assert len(requests) == attempts


@pytest.mark.parametrize("code", [429, 503])
def test_quota_or_overload_switches_to_fallback_model(gemini, monkeypatch, code):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(code) if len(requests) == 1 else httpx.Response(
        200, json={"status": "completed", "steps": [CALL]}))
    assert ask() == [CALL]
    assert [json.loads(request.content)["model"] for request in requests] == [
        "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


@pytest.mark.parametrize("code,expected", [(400, 502), (401, 503), (403, 503)])
def test_configuration_errors_do_not_switch_model(gemini, monkeypatch, code, expected):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(code))
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == expected and len(requests) == 1


def test_both_models_exhausted_reports_quota_without_retry(gemini, monkeypatch, retry_clock):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(429))
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == 429 and len(requests) == 2
    assert retry_clock[1] == []


def test_timeout_is_504_after_only_one_retry(gemini, retry_clock):
    install, requests = gemini

    def timeout(request):
        raise httpx.ReadTimeout("private details", request=request)

    install(timeout)
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == 504
    assert len(requests) == 2 and retry_clock[1] == [1]


@pytest.mark.parametrize("payload", [{"status": "incomplete", "steps": []}, {"status": "failed", "steps": [CALL]},
                                     {"status": "completed"}, ["not", "an", "object"]])
def test_invalid_provider_response_is_rejected(gemini, payload):
    install, _ = gemini
    install(lambda request: httpx.Response(200, json=payload))
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == 502


@pytest.mark.parametrize("error_type", [httpx.ConnectError, httpx.ReadError, httpx.ReadTimeout, httpx.RemoteProtocolError])
def test_temporary_network_error_retries_the_same_payload_once(gemini, retry_clock, caplog, error_type):
    install, requests = gemini

    def respond(request):
        if len(requests) == 1:
            raise error_type("test-secret private detail", request=request)
        return httpx.Response(200, json={"status": "completed", "steps": [CALL]})

    install(respond)
    assert ask() == [CALL]
    assert len(requests) == 2 and retry_clock[1] == [1]
    assert requests[0].content == requests[1].content
    assert "gemini_retry" in caplog.text and "retry=1/1" in caplog.text
    assert "test-secret" not in caplog.text and "private detail" not in caplog.text


def test_overload_switches_model_then_retries_only_the_failed_fallback(gemini, monkeypatch, retry_clock):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(503) if len(requests) < 3 else httpx.Response(
        200, json={"status": "completed", "steps": [CALL]}))
    assert ask() == [CALL]
    assert [json.loads(request.content)["model"] for request in requests] == [
        "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.1-flash-lite"]
    assert retry_clock[1] == [1]


def test_request_context_keeps_the_actual_fallback_model_for_output_diagnostics(gemini, monkeypatch):
    from app.telemetry import chat_measurement

    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(503) if len(requests) == 1 else httpx.Response(
        200, json={"status": "completed", "steps": [CALL]}))
    with chat_measurement() as metrics:
        assert ask() == [CALL]
        assert metrics.last_model == "gemini-3.1-flash-lite"
        assert metrics.http_requests == len(requests) == 2
    with chat_measurement() as next_request:
        assert next_request.last_model is None


def test_retry_allowance_is_shared_between_models_not_one_per_model(gemini, monkeypatch, retry_clock):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")

    def respond(request):
        if len(requests) == 1:
            raise httpx.ConnectError("private", request=request)
        return httpx.Response(503)

    install(respond)
    with pytest.raises(generator.GeminiError):
        ask()
    assert [json.loads(request.content)["model"] for request in requests] == [
        "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
    assert retry_clock[1] == [1]


@pytest.mark.parametrize("broken", [httpx.Response(200, text="<html>broken</html>"),
                                    httpx.Response(200, json={"status": "incomplete", "steps": []})])
def test_broken_provider_envelope_can_recover_without_another_agent_turn(gemini, broken):
    install, requests = gemini
    install(lambda request: broken if len(requests) == 1 else httpx.Response(
        200, json={"status": "completed", "steps": [CALL]}))
    assert ask() == [CALL] and len(requests) == 2


def test_retry_timeout_uses_only_the_remaining_time_budget(gemini, retry_clock):
    install, requests = gemini
    now, waits = retry_clock

    def respond(request):
        if len(requests) == 1:
            now[0] += 120
            raise httpx.ReadTimeout("private", request=request)
        return httpx.Response(200, json={"status": "completed", "steps": [CALL]})

    install(respond)
    assert ask() == [CALL]
    assert waits == [1] and requests[1].extensions["timeout"]["read"] == 29


def test_expired_budget_does_not_start_another_http_request(gemini, retry_clock):
    install, requests = gemini

    def respond(request):
        retry_clock[0][0] += 150
        raise httpx.ReadTimeout("private", request=request)

    install(respond)
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == 504
    assert len(requests) == 1 and retry_clock[1] == []


@pytest.mark.parametrize("rounds", [2, 3])
def test_transport_retries_do_not_restart_tools_or_increase_agent_rounds(gemini, monkeypatch, rounds):
    from app.rag.agent import loop
    from app.rag.agent.tools import ToolContext

    install, requests = gemini
    monkeypatch.setattr(loop, "system_prompt", lambda connection, count: "System")
    runner = Mock(return_value={"found": True})
    monkeypatch.setattr(loop, "run_tool", runner)

    def respond(request):
        if len(requests) % 2:
            raise httpx.ConnectError("temporary", request=request)
        turn = len(requests) // 2
        step = {"type": "function_call", "id": f"call-{turn}", "name": "search", "arguments": {"query": "Claymore"}}
        if turn == rounds:
            step |= {"name": "final_answer", "arguments": {"status": "direct", "answer": "Xin chào."}}
        return httpx.Response(200, json={"status": "completed", "steps": [step]})

    install(respond)
    run = loop.run_agent(ToolContext(connection=None), "probe", [], max_rounds=rounds, max_calls=4)
    assert run.requests == rounds and len(requests) == rounds * 2
    assert runner.call_count == rounds - 1
    assert json.loads(requests[-1].content)["generation_config"]["tool_choice"]["allowed_tools"]["tools"] == ["final_answer"]


@pytest.mark.parametrize("payload", [{"status": "completed", "steps": []}, completed({"wrong": "shape"}),
                                     {"status": "completed", "steps": [
                                         {"type": "model_output", "content": [{"type": "text", "text": "no JSON"}]}]}])
def test_request_json_rejects_output_outside_schema(gemini, payload):
    install, _ = gemini
    install(lambda request: httpx.Response(200, json=payload))
    with pytest.raises(generator.GeminiError):
        generator.request_json("System", {}, Answer)
