"""OpenAI Responses SDK transport, with one bounded HTTP retry inside a model turn.

Prompts are passed through unchanged. Output items, including encrypted reasoning,
are replayed by the agent loop. No provider/model fallback or whole-question retry.
"""
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC
from email.utils import parsedate_to_datetime
import json
import logging
from math import isfinite
from time import monotonic, perf_counter, sleep, time
from typing import Any
from uuid import uuid4

import httpx2
from openai import APIConnectionError, APIStatusError, APITimeoutError, DefaultHttpx2Client, OpenAI
from pydantic import BaseModel

from app.config import settings
from app.rag.schemas import strict_schema
from app.telemetry import current_metrics, event

logger = logging.getLogger(__name__)
# SDK debug logging includes request bodies; prompts and credentials must stay out of logs.
logging.getLogger("openai").setLevel(logging.WARNING)

OPENAI_BASE_URL = "https://api.openai.com/v1"
JSON_TIMEOUT_SECONDS = 30
MAX_OUTPUT_TOKENS = 2048
AGENT_TIMEOUT_SECONDS = 120
RETRY_DELAY_SECONDS = 1
RETRY_WINDOW_SECONDS = 30
AUTH_FAILURES = frozenset({401, 403})
QUOTA_FAILURES = frozenset({"insufficient_quota", "billing_hard_limit_reached"})

type Step = dict[str, Any]


class ModelError(Exception):
    def __init__(self, message: str, status_code: int = 502, *, retryable: bool = False,
                 retry_after: float | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable
        self.retry_after = retry_after


def _with_retry[T](call: Callable[[str, str, float], T], *, timeout: float = JSON_TIMEOUT_SECONDS) -> T:
    key = settings.openai_api_key.get_secret_value().strip()
    if not key:
        raise ModelError("Set OPENAI_API_KEY in the project .env and recreate backend", 503)
    model, retried = settings.openai_model, False
    call_id = uuid4().hex[:12]
    deadline = monotonic() + timeout + RETRY_WINDOW_SECONDS
    while True:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise ModelError("OpenAI request time budget exhausted; try again later", 504)
        try:
            return call(key, model, min(timeout, remaining))
        except ModelError as error:
            delay = error.retry_after if error.retry_after is not None else RETRY_DELAY_SECONDS
            if not error.retryable or retried or not isfinite(delay) or delay < 0 or deadline - monotonic() <= delay:
                raise
            retried = True
            logger.warning("event=openai_retry call_id=%s model=%s status=%d retry=1/1 delay_s=%g",
                           call_id, model, error.status_code, delay)
            sleep(delay)


def _retry_after(response: httpx2.Response) -> float | None:
    for header, divisor in (("retry-after-ms", 1000), ("retry-after", 1)):
        try:
            delay = float(response.headers[header]) / divisor
            if delay >= 0:
                return delay
        except (KeyError, ValueError):
            continue
    try:
        date = parsedate_to_datetime(response.headers["retry-after"])
        return max(0, date.replace(tzinfo=date.tzinfo or UTC).timestamp() - time())
    except (KeyError, ValueError, TypeError, OverflowError):
        return None


def _record_usage(body: Mapping[str, Any]) -> None:
    metrics = current_metrics()
    usage = body.get("usage")
    if metrics is None or not isinstance(usage, dict):
        return
    details = usage.get("input_tokens_details") or {}
    output_details = usage.get("output_tokens_details") or {}
    values = {"input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens"),
              "cached_input_tokens": details.get("cached_tokens") if isinstance(details, dict) else None,
              "cache_write_input_tokens": details.get("cache_write_tokens") if isinstance(details, dict) else None,
              "reasoning_tokens": output_details.get("reasoning_tokens") if isinstance(output_details, dict) else None}
    for field, value in values.items():
        if type(value) is int and value >= 0:
            setattr(metrics, field, getattr(metrics, field) + value)


def _post(key: str, request: Mapping[str, Any], *, timeout: float = JSON_TIMEOUT_SECONDS) -> dict[str, Any]:
    try:
        # The outer retry loop owns the deadline and retry budget, including SDK errors.
        with OpenAI(api_key=key, base_url=OPENAI_BASE_URL, timeout=timeout, max_retries=0,
                    http_client=DefaultHttpx2Client(timeout=timeout, trust_env=False,
                                                   follow_redirects=False)) as client:
            started, status = perf_counter(), "error"
            if metrics := current_metrics():
                metrics.http_requests += 1
                metrics.last_model = request.get("model")
            try:
                try:
                    raw = client.responses.with_raw_response.create(**request)
                except APIStatusError as error:
                    response = error.response
                else:
                    response = raw.http_response
                status = response.status_code
                _raise_for_status(response)
                # Preserve all native fields for reasoning replay and validate at our boundary.
                body = response.json()
            finally:
                event("llm_http", provider="openai", model=request.get("model"), status=status,
                      elapsed_ms=round((perf_counter() - started) * 1000, 3))
    except APITimeoutError:
        raise ModelError("OpenAI timed out; try again later", 504, retryable=True) from None
    except APIConnectionError as error:
        raise ModelError("Cannot connect to OpenAI; try again later", 503,
                         retryable=isinstance(error.__cause__, (httpx2.NetworkError,
                                                                 httpx2.RemoteProtocolError))) from None
    except ValueError:
        raise ModelError("OpenAI returned an invalid response", retryable=True) from None
    if not isinstance(body, dict):
        raise ModelError("OpenAI returned an invalid response")
    _record_usage(body)
    if body.get("status") != "completed":
        # Do not repeat a paid generation to repair a truncated final answer.
        raise ModelError("OpenAI response incomplete or failed; try a more focused question")
    output = body.get("output")
    if not isinstance(output, list) or any(not isinstance(item, dict) for item in output):
        raise ModelError("OpenAI returned an invalid response")
    for item in output:
        if item.get("type") == "function_call" and any(
                not isinstance(item.get(field), str) or not item[field]
                for field in ("name", "call_id", "arguments")):
            raise ModelError("OpenAI returned an invalid tool call")
    return body


def _raise_for_status(response: httpx2.Response) -> None:
    if response.status_code in AUTH_FAILURES:
        raise ModelError("OpenAI authentication failed; check OPENAI_API_KEY and project access", 503)
    if response.status_code == 429:
        try:
            body = response.json()
            error = body.get("error", {}) if isinstance(body, dict) else {}
            code = error.get("code") if isinstance(error, dict) else None
            code = code if isinstance(code, str) else None
        except ValueError:
            code = None
        raise ModelError("OpenAI rate limit or quota exceeded; try again later", 429,
                         retryable=code not in QUOTA_FAILURES, retry_after=_retry_after(response))
    if response.status_code >= 500:
        raise ModelError("OpenAI temporarily unavailable; try again later", 503,
                         retryable=True, retry_after=_retry_after(response))
    if response.is_error:
        raise ModelError("OpenAI rejected the request; check model configuration")


def call_agent(system_prompt: str, inputs: Sequence[Step], tools: Sequence[Mapping[str, Any]],
               allowed: Sequence[str]) -> list[Step]:
    """One model turn; force an allowed function and replay native Responses items."""
    def call(key: str, model: str, attempt_timeout: float) -> list[Step]:
        choice = ({"type": "function", "name": allowed[0]} if len(allowed) == 1 else
                  {"type": "allowed_tools", "mode": "required",
                   "tools": [{"type": "function", "name": name} for name in allowed]})
        request = {
            "model": model, "store": False,
            "input": [{"role": "developer", "content": system_prompt}, *inputs],
            "tools": list(tools), "tool_choice": choice,
            "reasoning": {"effort": settings.openai_reasoning_effort},
            "max_output_tokens": settings.openai_max_output_tokens,
        }
        return _post(key, request, timeout=attempt_timeout)["output"]

    return _with_retry(call, timeout=AGENT_TIMEOUT_SECONDS)


def request_json[T: BaseModel](system_prompt: str, payload: Mapping[str, Any], response_model: type[T]) -> T:
    """Structured response for offline evaluation; the judge prompt is not rewritten."""
    def call(key: str, model: str, attempt_timeout: float) -> T:
        request = {
            "model": model, "store": False,
            "input": [{"role": "developer", "content": system_prompt},
                      {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            "reasoning": {"effort": settings.openai_reasoning_effort},
            "max_output_tokens": MAX_OUTPUT_TOKENS,
            "text": {"format": {"type": "json_schema", "name": response_model.__name__,
                                "schema": strict_schema(response_model), "strict": True}},
        }
        output = _post(key, request, timeout=attempt_timeout)["output"]
        try:
            text = "".join(block.get("text", "") for item in output if item.get("type") == "message"
                           for block in item.get("content", []) if block.get("type") == "output_text")
            return response_model.model_validate_json(text)
        except (ValueError, TypeError, AttributeError):
            raise ModelError("OpenAI returned an invalid answer") from None

    return _with_retry(call)
