import json
from unittest.mock import Mock

import httpx2 as httpx
import pytest
from pydantic import BaseModel, SecretStr

from app.rag import generator


@pytest.fixture
def retry_clock(monkeypatch):
    now, waits = [0.0], []

    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(generator, "monotonic", lambda: now[0])
    monkeypatch.setattr(generator, "sleep", sleep)
    return now, waits


@pytest.fixture
def openai(monkeypatch, retry_clock):
    monkeypatch.setattr(generator.settings, "openai_api_key", SecretStr("test-secret"))
    requests = []
    original_client = httpx.Client

    def install(handler):
        def respond(request):
            requests.append(request)
            return handler(request)
        monkeypatch.setattr(generator, "DefaultHttpx2Client", lambda **kwargs: original_client(
            transport=httpx.MockTransport(respond), **kwargs))

    return install, requests


def completed(draft):
    return {"status": "completed", "output": [
        {"type": "reasoning", "id": "rs1", "summary": [], "encrypted_content": "opaque"},
        {"type": "message", "content": [{"type": "output_text", "text": json.dumps(draft)}]},
    ]}


class Answer(BaseModel):
    answer: str


TOOLS = [{"type": "function", "name": "final_answer", "description": "Finish",
          "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
          "strict": True}]
CALL = {"type": "function_call", "id": "fc1", "call_id": "call-1", "name": "final_answer",
        "arguments": '{"status": "direct"}'}


def ask():
    return generator.call_agent("System", [{"role": "user", "content": "Question"}], TOOLS, ["final_answer"])


def test_call_agent_forces_allowed_tools_and_returns_output(openai, retry_clock):
    install, requests = openai
    reasoning = {"type": "reasoning", "id": "rs1", "summary": [], "encrypted_content": "opaque"}
    install(lambda request: httpx.Response(200, json={"status": "completed", "output": [reasoning, CALL]}))
    steps = ask()
    assert steps == [reasoning, CALL]
    body = json.loads(requests[0].content)
    assert body["store"] is False and body["tools"] == TOOLS
    assert body["tool_choice"] == {"type": "function", "name": "final_answer"}
    assert body["input"] == [{"role": "developer", "content": "System"}, {"role": "user", "content": "Question"}]
    assert "test-secret" not in str(requests[0].url)
    assert requests[0].headers["authorization"] == "Bearer test-secret"
    assert body["max_output_tokens"] == 16384 and body["reasoning"] == {"effort": "low"}
    assert requests[0].extensions["timeout"]["read"] == 120
    assert len(requests) == 1 and retry_clock[1] == []


def test_intermediate_turn_requires_one_or_more_allowed_tools(openai):
    install, requests = openai
    install(lambda request: httpx.Response(200, json={"status": "completed", "output": [CALL]}))
    generator.call_agent("System", [], TOOLS, ["search", "final_answer"])
    assert json.loads(requests[0].content)["tool_choice"] == {
        "type": "allowed_tools", "mode": "required",
        "tools": [{"type": "function", "name": "search"}, {"type": "function", "name": "final_answer"}]}


def test_request_json_parses_schema_output(openai):
    install, requests = openai
    install(lambda request: httpx.Response(200, json=completed({"answer": "Ok"})))
    assert generator.request_json("System", {"question": "Q"}, Answer).answer == "Ok"
    body = json.loads(requests[0].content)
    assert body["text"]["format"]["type"] == "json_schema"
    assert json.loads(body["input"][1]["content"]) == {"question": "Q"}
    assert body["max_output_tokens"] == 2048
    assert requests[0].extensions["timeout"]["read"] == 30


def test_missing_key_never_calls_openai(monkeypatch):
    monkeypatch.setattr(generator.settings, "openai_api_key", SecretStr(""))
    monkeypatch.setattr(generator, "DefaultHttpx2Client", lambda **kwargs: pytest.fail("Unexpected network call"))
    with pytest.raises(generator.ModelError, match="OPENAI_API_KEY"):
        ask()


@pytest.mark.parametrize("code,expected,attempts", [(400, 502, 1), (401, 503, 1), (403, 503, 1),
                                                  (429, 429, 2), (500, 503, 2)])
def test_provider_errors_are_safe_and_only_transient_errors_retry(openai, code, expected, attempts):
    install, requests = openai
    install(lambda request: httpx.Response(code, json={"error": {"message": "test-secret private details"}}))
    with pytest.raises(generator.ModelError) as caught:
        ask()
    assert caught.value.status_code == expected
    assert "test-secret" not in str(caught.value) and "private" not in str(caught.value)
    assert len(requests) == attempts


def test_timeout_is_504_after_only_one_retry(openai, retry_clock):
    install, requests = openai
    def timeout(request):
        raise httpx.ReadTimeout("private details", request=request)
    install(timeout)
    with pytest.raises(generator.ModelError) as caught:
        ask()
    assert caught.value.status_code == 504 and len(requests) == 2 and retry_clock[1] == [1]


@pytest.mark.parametrize("payload", [{"status": "incomplete", "output": []}, {"status": "failed", "output": [CALL]},
                                    {"status": "completed"}, ["not", "an", "object"],
                                    {"status": "completed", "output": [None]},
                                    {"status": "completed", "output": [{"type": "function_call", "name": "search"}]}])
def test_invalid_provider_response_is_rejected_without_retry(openai, payload):
    install, requests = openai
    install(lambda request: httpx.Response(200, json=payload))
    with pytest.raises(generator.ModelError) as caught:
        ask()
    assert caught.value.status_code == 502 and len(requests) == 1


@pytest.mark.parametrize("error_type", [httpx.ConnectError, httpx.ReadError, httpx.ReadTimeout, httpx.RemoteProtocolError])
def test_temporary_network_error_retries_the_same_payload_once(openai, retry_clock, caplog, error_type):
    install, requests = openai
    def respond(request):
        if len(requests) == 1:
            raise error_type("test-secret private detail", request=request)
        return httpx.Response(200, json={"status": "completed", "output": [CALL]})
    install(respond)
    assert ask() == [CALL]
    assert len(requests) == 2 and retry_clock[1] == [1]
    assert requests[0].content == requests[1].content
    assert "openai_retry" in caplog.text and "retry=1/1" in caplog.text
    assert "test-secret" not in caplog.text and "private detail" not in caplog.text


def test_request_context_keeps_model_for_output_diagnostics(openai):
    from app.telemetry import chat_measurement
    install, requests = openai
    install(lambda request: httpx.Response(200, json={"status": "completed", "output": [CALL]}))
    with chat_measurement() as metrics:
        assert ask() == [CALL]
        assert metrics.last_model == "gpt-6-luna" and metrics.http_requests == len(requests) == 1
    with chat_measurement() as next_request:
        assert next_request.last_model is None


def test_invalid_json_can_recover_without_another_agent_turn(openai):
    install, requests = openai
    install(lambda request: httpx.Response(200, text="<html>broken</html>") if len(requests) == 1 else
            httpx.Response(200, json={"status": "completed", "output": [CALL]}))
    assert ask() == [CALL] and len(requests) == 2


def test_retry_timeout_uses_only_the_remaining_time_budget(openai, retry_clock):
    install, requests = openai
    now, waits = retry_clock
    def respond(request):
        if len(requests) == 1:
            now[0] += 120
            raise httpx.ReadTimeout("private", request=request)
        return httpx.Response(200, json={"status": "completed", "output": [CALL]})
    install(respond)
    assert ask() == [CALL]
    assert waits == [1] and requests[1].extensions["timeout"]["read"] == 29


def test_expired_budget_does_not_start_another_http_request(openai, retry_clock):
    install, requests = openai
    def respond(request):
        retry_clock[0][0] += 150
        raise httpx.ReadTimeout("private", request=request)
    install(respond)
    with pytest.raises(generator.ModelError) as caught:
        ask()
    assert caught.value.status_code == 504 and len(requests) == 1 and retry_clock[1] == []


@pytest.mark.parametrize("rounds", [2, 3])
def test_transport_retries_do_not_restart_tools_or_increase_agent_rounds(openai, monkeypatch, rounds):
    from app.rag.agent import loop
    from app.rag.agent.tools import ToolContext
    install, requests = openai
    monkeypatch.setattr(loop, "agent_setup", lambda connection, count: ("System", loop.DECLARATIONS))
    runner = Mock(return_value={"found": True})
    monkeypatch.setattr(loop, "run_tool", runner)
    def respond(request):
        if len(requests) % 2:
            raise httpx.ConnectError("temporary", request=request)
        turn = len(requests) // 2
        arguments = {"query": "Claymore"} if turn < rounds else {"status": "direct", "answer": "Xin chào."}
        step = {"type": "function_call", "id": f"fc-{turn}", "call_id": f"call-{turn}",
                "name": "search" if turn < rounds else "final_answer", "arguments": json.dumps(arguments)}
        return httpx.Response(200, json={"status": "completed", "output": [step]})
    install(respond)
    run = loop.run_agent(ToolContext(connection=None), "probe", [], max_rounds=rounds, max_calls=4)
    assert run.requests == rounds and len(requests) == rounds * 2
    assert runner.call_count == rounds - 1
    assert json.loads(requests[-1].content)["tool_choice"] == {"type": "function", "name": "final_answer"}


@pytest.mark.parametrize("payload", [{"status": "completed", "output": []}, completed({"wrong": "shape"}),
                                    {"status": "completed", "output": [
                                        {"type": "message", "content": [{"type": "output_text", "text": "no JSON"}]}]}])
def test_request_json_rejects_output_outside_schema(openai, payload):
    install, _ = openai
    install(lambda request: httpx.Response(200, json=payload))
    with pytest.raises(generator.ModelError):
        generator.request_json("System", {}, Answer)


@pytest.mark.parametrize("headers,delay", [({"Retry-After": "7"}, 7),
                                        ({"retry-after-ms": "2500"}, 2.5),
                                        ({"Retry-After": "nan"}, 1)])
def test_retry_respects_valid_provider_delay(openai, retry_clock, headers, delay):
    install, requests = openai
    install(lambda request: httpx.Response(429, headers=headers) if len(requests) == 1 else
            httpx.Response(200, json={"status": "completed", "output": [CALL]}))
    assert ask() == [CALL]
    assert retry_clock[1] == [delay]


def test_retry_delay_cannot_exceed_remaining_deadline(openai, retry_clock):
    install, requests = openai
    install(lambda request: httpx.Response(429, headers={"Retry-After": "200"}))
    with pytest.raises(generator.ModelError):
        ask()
    assert len(requests) == 1 and retry_clock[1] == []


def test_retry_after_http_date_is_respected(openai, retry_clock, monkeypatch):
    from email.utils import formatdate
    monkeypatch.setattr(generator, "time", lambda: 1700000000)
    install, requests = openai
    install(lambda request: httpx.Response(429, headers={"Retry-After": formatdate(1700000009, usegmt=True)})
            if len(requests) == 1 else httpx.Response(200, json={"status": "completed", "output": [CALL]}))
    assert ask() == [CALL] and retry_clock[1] == [9]


@pytest.mark.parametrize("code", [{"private": "data"}, ["private"], None])
def test_malformed_provider_error_code_still_produces_safe_model_error(openai, code):
    install, requests = openai
    install(lambda request: httpx.Response(429, json={"error": {"code": code}}))
    with pytest.raises(generator.ModelError) as caught:
        ask()
    assert caught.value.status_code == 429 and "private" not in str(caught.value)
    assert len(requests) == 2


@pytest.mark.parametrize("content", [None, "private", [None], [{"type": "output_text", "text": {"private": "data"}}]])
def test_malformed_judge_content_is_a_safe_model_error(openai, content):
    install, _ = openai
    install(lambda request: httpx.Response(200, json={"status": "completed", "output": [
        {"type": "message", "content": content}]}))
    with pytest.raises(generator.ModelError):
        generator.request_json("System", {}, Answer)
