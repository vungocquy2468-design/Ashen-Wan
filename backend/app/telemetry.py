"""Request-local chat measurements; never include prompts, arguments or source text."""
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
import json
import logging
from time import perf_counter
from uuid import uuid4

logger = logging.getLogger("ashen_wan.metrics")


@dataclass
class ChatMetrics:
    trace_id: str = field(default_factory=lambda: uuid4().hex[:16])
    agent_rounds: int = 0
    agent_attempts: int = 0
    http_requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cached_input_tokens: int = 0
    cache_write_input_tokens: int = 0
    reasoning_tokens: int = 0
    last_model: str | None = None
    tool_calls: int = 0
    cache: str = "disabled"
    stage_ms: dict[str, float] = field(default_factory=dict)


_current: ContextVar[ChatMetrics | None] = ContextVar("chat_metrics", default=None)


def current_metrics() -> ChatMetrics | None:
    return _current.get()


def event(name: str, **fields: object) -> None:
    metrics = current_metrics()
    logger.info(json.dumps({"event": name, "trace_id": metrics.trace_id if metrics else "-", **fields}))


@contextmanager
def chat_measurement() -> Iterator[ChatMetrics]:
    if existing := current_metrics():
        yield existing
        return
    metrics = ChatMetrics()
    token = _current.set(metrics)
    started, status = perf_counter(), "error"
    try:
        yield metrics
        status = "ok"
    finally:
        event("chat_metrics", status=status, agent_rounds=metrics.agent_rounds, agent_attempts=metrics.agent_attempts,
              http_requests=metrics.http_requests, tool_calls=metrics.tool_calls, cache=metrics.cache,
              input_tokens=metrics.input_tokens, output_tokens=metrics.output_tokens,
              cached_input_tokens=metrics.cached_input_tokens, cache_write_input_tokens=metrics.cache_write_input_tokens,
              reasoning_tokens=metrics.reasoning_tokens,
              total_ms=round((perf_counter() - started) * 1000, 3),
              **{f"{stage}_ms": round(elapsed, 3) for stage, elapsed in metrics.stage_ms.items()})
        _current.reset(token)


@contextmanager
def measure(stage: str, **labels: object) -> Iterator[None]:
    started, status = perf_counter(), "error"
    try:
        yield
        status = "ok"
    finally:
        elapsed = (perf_counter() - started) * 1000
        if metrics := current_metrics():
            metrics.stage_ms[stage] = metrics.stage_ms.get(stage, 0) + elapsed
        event(stage, elapsed_ms=round(elapsed, 3), status=status, **labels)
