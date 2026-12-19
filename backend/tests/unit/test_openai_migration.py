import json
import logging
from unittest.mock import Mock

import httpx2 as httpx
import pytest
from pydantic import BaseModel, SecretStr

from app.rag import generator
from app.rag.agent import loop, tools
from app.services import chat_cache
from app.telemetry import chat_measurement


def call(name="final_answer", arguments=None, call_id="c1"):
    return {"type": "function_call", "id": "fc_" + call_id, "call_id": call_id, "name": name,
            "arguments": json.dumps(arguments or {"status": "direct", "answer": "Hello"})}


def completed(output, **extra):
    return {"status": "completed", "output": output, **extra}


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setattr(generator.settings, "openai_api_key", SecretStr("private-test-key"), raising=False)
    monkeypatch.setattr(generator, "sleep", lambda seconds: None)
    original = httpx.Client
    requests = []

    def install(handler):
        def respond(request):
            requests.append(request)
            return handler(request)
        monkeypatch.setattr(generator, "DefaultHttpx2Client", lambda **kwargs: original(
            transport=httpx.MockTransport(respond), **kwargs))

    return install, requests


def ask():
    return generator.call_agent("Exact prompt\nDo not change.", [{"role": "user", "content": "Question"}],
                                loop.DECLARATIONS, ["final_answer"])


def test_native_responses_payload_preserves_prompt_and_uses_bearer(provider):
    install, requests = provider
    reasoning = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "opaque"}
    install(lambda request: httpx.Response(200, json=completed([reasoning, call()])))
    assert ask() == [reasoning, call()]
    [request] = requests
    body = json.loads(request.content)
    assert str(request.url) == "https://api.openai.com/v1/responses"
    assert request.headers["authorization"] == "Bearer private-test-key"
    assert not any(name.endswith("api-key") for name in request.headers)
    assert body["input"][0] == {"role": "developer", "content": "Exact prompt\nDo not change."}
    assert body["input"][1] == {"role": "user", "content": "Question"}
    assert body["model"] == "gpt-6-luna" and body["store"] is False
    assert body["reasoning"] == {"effort": "low"}
    assert body["max_output_tokens"] == 16384
    assert body["tool_choice"] == {"type": "function", "name": "final_answer"}


def test_all_tool_schemas_are_strict_and_keep_original_descriptions():
    def check(node):
        if isinstance(node, dict):
            assert "default" not in node
            if node.get("type") == "object":
                assert node["additionalProperties"] is False
                assert set(node["required"]) == set(node.get("properties", {}))
            for value in node.values():
                check(value)
        elif isinstance(node, list):
            for value in node:
                check(value)
    for tool in tools.TOOLS:
        declaration = tool.declaration()
        assert declaration["strict"] is True and declaration["description"] == tool.description
        check(declaration["parameters"])
    assert {node.get("type") for node in tools.TOOLS[0].declaration()["parameters"]["properties"]["table"]["anyOf"]} == {"string", "null"}


def test_usage_is_recorded_even_when_output_is_incomplete(provider, caplog):
    install, requests = provider
    install(lambda request: httpx.Response(200, json={
        "status": "incomplete", "output": [], "usage": {"input_tokens": 120,
        "input_tokens_details": {"cached_tokens": 40, "cache_write_tokens": 20},
        "output_tokens": 60, "output_tokens_details": {"reasoning_tokens": 50}}}))
    caplog.set_level(logging.INFO, logger="ashen_wan.metrics")
    with chat_measurement() as metrics:
        with pytest.raises(generator.ModelError, match="incomplete"):
            ask()
        assert (metrics.input_tokens, metrics.output_tokens, metrics.cached_input_tokens,
                metrics.cache_write_input_tokens, metrics.reasoning_tokens) == (120, 60, 40, 20, 50)
    assert len(requests) == 1 and "private-test-key" not in caplog.text


@pytest.mark.parametrize("code", ["insufficient_quota", "billing_hard_limit_reached"])
def test_exhausted_credit_does_not_retry_or_switch_provider(provider, code):
    install, requests = provider
    install(lambda request: httpx.Response(429, json={"error": {"code": code, "message": "private"}}))
    with pytest.raises(generator.ModelError) as caught:
        ask()
    assert caught.value.status_code == 429 and len(requests) == 1
    assert "private" not in str(caught.value)


@pytest.mark.parametrize("code", [429, 500, 503])
def test_temporary_failure_retries_same_openai_model_once(provider, code):
    install, requests = provider
    install(lambda request: httpx.Response(code) if len(requests) == 1 else
            httpx.Response(200, json=completed([call()])))
    assert ask() == [call()] and len(requests) == 2
    assert requests[0].content == requests[1].content
    assert all(request.url.host == "api.openai.com" for request in requests)


def test_judge_uses_structured_responses_without_editing_prompt(provider):
    class Verdict(BaseModel):
        faithful: bool
    install, requests = provider
    install(lambda request: httpx.Response(200, json=completed([
        {"type": "message", "role": "assistant", "content": [
            {"type": "output_text", "text": '{"faithful": true}'}]}])))
    assert generator.request_json("Exact judge prompt", {"query": "Q"}, Verdict).faithful
    body = json.loads(requests[0].content)
    assert body["input"][0]["content"] == "Exact judge prompt"
    assert body["text"]["format"]["type"] == "json_schema"
    assert body["text"]["format"]["strict"] is True
    assert "generation_config" not in body


def test_native_call_outputs_and_reasoning_are_replayed(provider, monkeypatch):
    install, requests = provider
    monkeypatch.setattr(loop, "agent_setup", lambda connection, count: ("Unchanged prompt", loop.DECLARATIONS))
    runner = Mock(return_value={"found": True})
    monkeypatch.setattr(loop, "run_tool", runner)
    reasoning = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "opaque"}
    install(lambda request: httpx.Response(200, json=completed(
        [reasoning, call("search", {"query": "Claymore"})] if len(requests) == 1 else [call()])))
    run = loop.run_agent(tools.ToolContext(None), "Q", [], max_rounds=3, max_calls=4)
    assert run.requests == 2 and runner.call_count == 1
    inputs = json.loads(requests[1].content)["input"]
    assert reasoning in inputs
    assert any(item.get("type") == "function_call_output" and item["call_id"] == "c1" for item in inputs)


def test_last_turn_is_enforced_locally_without_executing_another_lookup(provider, monkeypatch):
    install, requests = provider
    monkeypatch.setattr(loop, "agent_setup", lambda connection, count: ("Prompt", loop.DECLARATIONS))
    runner = Mock(return_value={"found": True})
    monkeypatch.setattr(loop, "run_tool", runner)
    install(lambda request: httpx.Response(200, json=completed([call("search", {"query": "x y"})])))
    with pytest.raises(generator.ModelError, match="final_answer"):
        loop.run_agent(tools.ToolContext(None), "Q", [], max_rounds=3, max_calls=4)
    assert len(requests) == 3 and runner.call_count == 2


def test_rotating_secret_does_not_partition_cache(monkeypatch):
    monkeypatch.setattr(chat_cache.settings, "openai_api_key", SecretStr("private-first"), raising=False)
    first = chat_cache.cache_key("Q", [], None, 5)
    monkeypatch.setattr(chat_cache.settings, "openai_api_key", SecretStr("private-second"), raising=False)
    assert chat_cache.cache_key("Q", [], None, 5) == first
