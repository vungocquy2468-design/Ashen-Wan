import json

import httpx
import pytest
from pydantic import SecretStr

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


def test_generate_sends_history_only_when_present(gemini):
    install, requests = gemini
    install(lambda request: httpx.Response(200, json=completed(
        {"answer": "Ok [1].", "citations": [1], "insufficient_evidence": False})))
    generator.generate("Question", [])
    assert "history" not in json.loads(json.loads(requests[0].content)["input"])
    history = [{"question": "Sword?", "answer": "A weapon."}]
    generator.generate("It weighs?", [], history=history, follow_up_of="Sword?")
    payload = json.loads(json.loads(requests[1].content)["input"])
    assert payload["history"] == history and payload["follow_up_of"] == "Sword?"
    assert list(payload) == ["question", "history", "follow_up_of", "evidence"]


def test_generate_sends_stateless_bounded_request_and_parses_json(gemini):
    install, requests = gemini
    install(lambda request: httpx.Response(200, json=completed(
        {"answer": "Damage is 190 [1].", "citations": [1], "insufficient_evidence": False})))
    result = generator.generate("Sword damage?", [{"id": 1, "text": "physical_damage: 190"}])
    assert result.answer == "Damage is 190 [1]."
    body = json.loads(requests[0].content)
    assert body["store"] is False
    assert body["model"] == "gemini-3.5-flash-lite"
    assert body["response_format"]["mime_type"] == "application/json"
    assert "physical_damage: 190" in body["input"]
    assert body["system_instruction"]
    assert "test-secret" not in str(requests[0].url)
    assert requests[0].headers["x-goog-api-key"] == "test-secret"


def test_missing_key_never_calls_google(monkeypatch):
    monkeypatch.setattr(generator.settings, "gemini_api_key", SecretStr(""))
    monkeypatch.setattr(generator.httpx, "Client", lambda **kwargs: pytest.fail("Unexpected network call"))
    with pytest.raises(generator.GeminiError, match="GEMINI_API_KEY"):
        generator.generate("Question", [])


@pytest.mark.parametrize("code,expected", [(400, 502), (401, 503), (403, 503), (429, 429), (500, 503)])
def test_provider_errors_are_safe_without_retries(gemini, code, expected):
    install, requests = gemini
    install(lambda request: httpx.Response(code, json={"error": {"message": "test-secret private details"}}))
    with pytest.raises(generator.GeminiError) as caught:
        generator.generate("Question", [])
    assert caught.value.status_code == expected
    assert "test-secret" not in str(caught.value)
    assert "private" not in str(caught.value)
    assert len(requests) == 1


@pytest.mark.parametrize("code", [429, 503])
def test_quota_or_overload_switches_to_fallback_model(gemini, monkeypatch, code):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(code) if len(requests) == 1 else httpx.Response(200, json=completed(
        {"answer": "Ok [1].", "citations": [1], "insufficient_evidence": False})))
    assert generator.generate("Question", []).answer == "Ok [1]."
    assert [json.loads(request.content)["model"] for request in requests] == [
        "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


@pytest.mark.parametrize("code,expected", [(400, 502), (401, 503)])
def test_configuration_errors_do_not_switch_model(gemini, monkeypatch, code, expected):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(code))
    with pytest.raises(generator.GeminiError) as caught:
        generator.generate("Question", [])
    assert caught.value.status_code == expected and len(requests) == 1


def test_both_models_exhausted_reports_quota(gemini, monkeypatch):
    install, requests = gemini
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "gemini-3.1-flash-lite")
    install(lambda request: httpx.Response(429))
    with pytest.raises(generator.GeminiError) as caught:
        generator.generate("Question", [])
    assert caught.value.status_code == 429 and len(requests) == 2


def test_timeout_is_504(gemini):
    install, _ = gemini

    def timeout(request):
        raise httpx.ReadTimeout("private details", request=request)

    install(timeout)
    with pytest.raises(generator.GeminiError) as caught:
        generator.generate("Question", [])
    assert caught.value.status_code == 504


@pytest.mark.parametrize("payload", [
    {"status": "incomplete", "steps": []},
    {"status": "completed", "steps": []},
    {"status": "completed", "steps": [{"type": "model_output", "content": [{"type": "text", "text": "not JSON"}]}]},
    completed({"answer": "", "citations": [1], "insufficient_evidence": False}),
    completed({"answer": "Answer", "citations": [True], "insufficient_evidence": False}),
])
def test_invalid_provider_output_is_rejected(gemini, payload):
    install, _ = gemini
    install(lambda request: httpx.Response(200, json=payload))
    with pytest.raises(generator.GeminiError) as caught:
        generator.generate("Question", [])
    assert caught.value.status_code == 502
