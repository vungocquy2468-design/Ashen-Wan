"""Exercise the real SDK over a fake HTTP boundary; no OpenAI calls or real keys."""
import json
import logging

import httpx2
import openai
import pytest
from pydantic import SecretStr

from app.rag import generator
from app.telemetry import chat_measurement


@pytest.fixture
def sdk_http(monkeypatch):
    monkeypatch.setattr(generator.settings, "openai_api_key", SecretStr("sdk-test-key"))
    monkeypatch.setattr(generator, "sleep", lambda seconds: None)
    requests, clients = [], []

    def install(handler):
        def respond(request):
            requests.append(request)
            return handler(request)

        def client(**kwargs):
            instance = httpx2.Client(transport=httpx2.MockTransport(respond), **kwargs)
            clients.append(instance)
            return instance

        monkeypatch.setattr(generator, "DefaultHttpx2Client", client)

    return install, requests, clients


def ask():
    return generator.call_agent("Unchanged prompt", [{"role": "user", "content": "Question"}], [],
                                ["final_answer"])


def test_sdk_preserves_native_output_unknown_fields_and_fixed_endpoint(sdk_http, monkeypatch, caplog):
    install, requests, clients = sdk_http
    monkeypatch.setenv("OPENAI_BASE_URL", "https://untrusted.invalid/v1")
    caplog.set_level(logging.DEBUG)
    output = [{"type": "reasoning", "id": "rs_1", "encrypted_content": "opaque", "new_field": 7},
              {"type": "function_call", "call_id": "c1", "name": "final_answer",
               "arguments": "{}", "future_extension": {"preserved": True}}]
    install(lambda request: httpx2.Response(200, json={"status": "completed", "output": output}))

    with chat_measurement() as metrics:
        assert ask() == output
        assert metrics.http_requests == 1

    [request] = requests
    assert str(request.url) == "https://api.openai.com/v1/responses"
    assert request.headers["x-stainless-package-version"] == openai.__version__
    assert request.headers["authorization"] == "Bearer sdk-test-key"
    body = json.loads(request.content)
    assert body["input"][0] == {"role": "developer", "content": "Unchanged prompt"}
    assert body["model"] == "gpt-6-luna" and body["store"] is False
    assert "sdk-test-key" not in caplog.text and "Unchanged prompt" not in caplog.text
    assert all(client.is_closed for client in clients)


@pytest.mark.parametrize("status", [408, 409, 500])
def test_sdk_does_not_add_automatic_retries(sdk_http, status, caplog):
    install, requests, clients = sdk_http
    install(lambda request: httpx2.Response(status, json={"error": {"message": "sdk-test-key private"}}))

    with chat_measurement() as metrics:
        with pytest.raises(generator.ModelError) as caught:
            ask()
        expected_http = 2 if status == 500 else 1
        assert metrics.http_requests == len(requests) == expected_http
    assert caught.value.status_code == (503 if status == 500 else 502)
    assert "sdk-test-key" not in str(caught.value) + caplog.text
    assert all(client.is_closed for client in clients)
