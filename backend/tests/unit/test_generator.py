import json

import httpx
import pytest
from pydantic import BaseModel, SecretStr

from app.rag import generator


@pytest.fixture
def gemini(monkeypatch):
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


def test_call_agent_forces_allowed_tools_and_returns_steps(gemini):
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


def test_request_json_parses_schema_output(gemini):
    install, requests = gemini
    install(lambda request: httpx.Response(200, json=completed({"answer": "Ok"})))
    assert generator.request_json("System", {"question": "Q"}, Answer).answer == "Ok"
    body = json.loads(requests[0].content)
    assert body["response_format"]["mime_type"] == "application/json"
    assert json.loads(body["input"]) == {"question": "Q"}


def test_missing_key_never_calls_google(monkeypatch):
    monkeypatch.setattr(generator.settings, "gemini_api_key", SecretStr(""))
    monkeypatch.setattr(generator.httpx, "Client", lambda **kwargs: pytest.fail("Unexpected network call"))
    with pytest.raises(generator.GeminiError, match="GEMINI_API_KEY"):
        ask()


@pytest.mark.parametrize("code,expected", [(400, 502), (401, 503), (403, 503), (429, 429), (500, 503)])
def test_provider_errors_are_safe_without_retries(gemini, code, expected):
    install, requests = gemini
    install(lambda request: httpx.Response(code, json={"error": {"message": "test-secret private details"}}))
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == expected
    assert "test-secret" not in str(caught.value)
    assert "private" not in str(caught.value)
    assert len(requests) == 1


@pytest.mark.parametrize("code", [429, 503])
def test_quota_or_overload_switches_to_fallback_model(gemini, monkeypatch, code):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(code) if len(requests) == 1 else httpx.Response(
        200, json={"status": "completed", "steps": [CALL]}))
    assert ask() == [CALL]
    assert [json.loads(request.content)["model"] for request in requests] == [
        "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


@pytest.mark.parametrize("code,expected", [(400, 502), (401, 503)])
def test_configuration_errors_do_not_switch_model(gemini, monkeypatch, code, expected):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(code))
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == expected and len(requests) == 1


def test_both_models_exhausted_reports_quota(gemini, monkeypatch):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(429))
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == 429 and len(requests) == 2


def test_timeout_is_504(gemini):
    install, _ = gemini

    def timeout(request):
        raise httpx.ReadTimeout("private details", request=request)

    install(timeout)
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == 504


@pytest.mark.parametrize("payload", [{"status": "incomplete", "steps": []}, {"status": "failed", "steps": [CALL]},
                                     {"status": "completed"}, ["not", "an", "object"]])
def test_invalid_provider_response_is_rejected(gemini, payload):
    install, _ = gemini
    install(lambda request: httpx.Response(200, json=payload))
    with pytest.raises(generator.GeminiError) as caught:
        ask()
    assert caught.value.status_code == 502


@pytest.mark.parametrize("payload", [{"status": "completed", "steps": []}, completed({"wrong": "shape"}),
                                     {"status": "completed", "steps": [
                                         {"type": "model_output", "content": [{"type": "text", "text": "no JSON"}]}]}])
def test_request_json_rejects_output_outside_schema(gemini, payload):
    install, _ = gemini
    install(lambda request: httpx.Response(200, json=payload))
    with pytest.raises(generator.GeminiError):
        generator.request_json("System", {}, Answer)
