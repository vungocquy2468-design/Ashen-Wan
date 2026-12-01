import json
import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import httpx
import pytest
from pydantic import SecretStr

from app import telemetry
from app.rag import generator


def test_http_count_includes_failed_attempts_and_metrics_do_not_log_payload(monkeypatch, caplog):
    monkeypatch.setattr(generator.settings, "gemini_api_key", SecretStr("private-key"))
    monkeypatch.setattr(generator.settings, "gemini_fallback_model", "")
    monkeypatch.setattr(generator, "sleep", lambda seconds: None)
    original = httpx.Client
    attempts = []

    def respond(request):
        attempts.append(request)
        if len(attempts) == 1:
            raise httpx.ConnectError("private-provider-error", request=request)
        return httpx.Response(200, json={"status": "completed", "steps": []})

    monkeypatch.setattr(generator.httpx, "Client", lambda **kwargs:
                        original(transport=httpx.MockTransport(respond), **kwargs))
    caplog.set_level(logging.INFO, logger="ashen_wan.metrics")
    with telemetry.chat_measurement() as metrics:
        generator.call_agent("private-prompt", [], [], [])
        assert metrics.http_requests == len(attempts) == 2
    events = [json.loads(record.message) for record in caplog.records if record.name == "ashen_wan.metrics"]
    assert [event["status"] for event in events if event["event"] == "gemini_http"] == ["error", 200]
    assert events[-1]["event"] == "chat_metrics" and events[-1]["http_requests"] == 2
    assert all(event["trace_id"] == metrics.trace_id for event in events)
    assert "private-" not in " ".join(record.message for record in caplog.records if record.name == "ashen_wan.metrics")


def test_http_count_survives_failure(monkeypatch):
    original = httpx.Client
    monkeypatch.setattr(generator.httpx, "Client", lambda **kwargs: original(
        transport=httpx.MockTransport(lambda request: httpx.Response(429)), **kwargs))
    with telemetry.chat_measurement() as metrics:
        with pytest.raises(generator.GeminiError):
            generator._post("secret", {"model": "test"})
    assert metrics.http_requests == 1


def test_measurements_are_isolated_between_concurrent_requests():
    barrier = Barrier(2)

    def run(count):
        with telemetry.chat_measurement() as metrics:
            barrier.wait(timeout=5)
            metrics.http_requests += count
            return metrics.trace_id, metrics.http_requests

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(run, count) for count in (1, 3)]
        results = [future.result(timeout=5) for future in futures]
    assert [count for _, count in results] == [1, 3]
    assert results[0][0] != results[1][0]
    assert telemetry.current_metrics() is None


def test_stage_durations_are_measured_separately(monkeypatch):
    times = iter([0, 1, 1.4, 2, 2.3, 3])
    monkeypatch.setattr(telemetry, "perf_counter", lambda: next(times))
    with telemetry.chat_measurement() as metrics:
        with telemetry.measure("gemini_turn", round=1):
            pass
        with telemetry.measure("tool", tool="search", round=1):
            pass
    assert metrics.stage_ms == pytest.approx({"gemini_turn": 400, "tool": 300})
