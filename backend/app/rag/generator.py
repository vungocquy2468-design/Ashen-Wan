"""Gọi Gemini qua REST Interactions API (httpx, không SDK).

- call_agent(): một lượt của agent: gửi lịch sử + khai báo công cụ, Gemini BẮT BUỘC gọi một công cụ
  trong danh sách cho phép (tool_choice mode "any"). Trả các step để vòng lặp gửi lại nguyên văn.
- request_json(): một lượt trả JSON theo schema (dùng cho bộ chấm offline).

Cả hai chuyển model khi Google trả 429/5xx; lỗi tạm thời được thử lại tối đa một lần trong cùng lượt.
"""
from collections.abc import Callable, Mapping, Sequence
import json
import logging
from time import monotonic, perf_counter, sleep
from typing import Any
from uuid import uuid4

import httpx
from pydantic import BaseModel

from app.config import settings
from app.telemetry import current_metrics, event

logger = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_API_REVISION = "2026-05-20"
GEMINI_TIMEOUT_SECONDS = 30
MAX_OUTPUT_TOKENS = 2048
MAX_AGENT_OUTPUT_TOKENS = 65536  # Hai model mặc định hỗ trợ; đủ chỗ cho toàn văn nguồn được dịch.
AGENT_TIMEOUT_SECONDS = 120
RETRY_DELAY_SECONDS = 1
RETRY_WINDOW_SECONDS = 30  # Dự phòng chung cho retry/fallback, không nhân timeout theo số lần thử.
AUTH_FAILURES = frozenset({401, 403})
FAILED_STATUSES = frozenset({"failed", "cancelled", "incomplete"})

type Step = dict[str, Any]


class GeminiError(Exception):
    def __init__(self, message: str, status_code: int = 502, *, fallback: bool = False,
                 retryable: bool = False) -> None:
        super().__init__(message)
        self.status_code = status_code
        # True: lỗi do model đang hết hạn mức/quá tải, model dự phòng có thể trả lời.
        self.fallback = fallback
        self.retryable = retryable


def models() -> list[str]:
    # Model chính trước; model dự phòng (nếu cấu hình và khác) dùng khi model chính hết hạn mức/quá tải.
    fallback = settings.gemini_fallback_model.strip()
    return [settings.gemini_model] + ([fallback] if fallback and fallback != settings.gemini_model else [])


def _with_fallback[T](call: Callable[[str, str, float], T], *, timeout: float = GEMINI_TIMEOUT_SECONDS) -> T:
    key = settings.gemini_api_key.get_secret_value().strip()
    if not key:
        raise GeminiError("Set GEMINI_API_KEY in the project .env and recreate backend", 503)
    choices, model_index, retried = models(), 0, False
    call_id = uuid4().hex[:12]
    deadline = monotonic() + timeout + RETRY_WINDOW_SECONDS
    while True:
        model = choices[model_index]
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise GeminiError("Gemini request time budget exhausted; try again later", 504)
        try:
            return call(key, model, min(timeout, remaining))
        except GeminiError as error:
            # Chuyển model trước như cũ; chỉ một retry dùng chung cho cả hai model, tối đa 3 HTTP/lượt.
            if error.fallback and model_index + 1 < len(choices):
                model_index += 1
                logger.warning("event=gemini_fallback call_id=%s model=%s status=%d next_model=%s",
                               call_id, model, error.status_code, choices[model_index])
                continue
            if not error.retryable or retried or deadline - monotonic() <= RETRY_DELAY_SECONDS:
                raise
            retried = True
            logger.warning("event=gemini_retry call_id=%s model=%s status=%d retry=1/1 delay_s=%d",
                           call_id, model, error.status_code, RETRY_DELAY_SECONDS)
            sleep(RETRY_DELAY_SECONDS)


def _post(key: str, request: Mapping[str, Any], *, timeout: float = GEMINI_TIMEOUT_SECONDS) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            started, status = perf_counter(), "error"
            if metrics := current_metrics():
                metrics.http_requests += 1
                metrics.last_model = request.get("model")
            try:
                response = client.post(GEMINI_URL, headers={"x-goog-api-key": key, "Api-Revision": GEMINI_API_REVISION},
                                       json=request)
                status = response.status_code
            finally:
                event("gemini_http", model=request.get("model"), status=status,
                      elapsed_ms=round((perf_counter() - started) * 1000, 3))
        _raise_for_status(response)
        body = response.json()
    except httpx.TimeoutException:
        raise GeminiError("Gemini timed out; try again later", 504, retryable=True) from None
    except httpx.HTTPError as error:
        raise GeminiError("Cannot connect to Gemini; try again later", 503,
                          retryable=isinstance(error, (httpx.NetworkError, httpx.RemoteProtocolError))) from None
    except ValueError:
        raise GeminiError("Gemini returned an invalid response", retryable=True) from None
    if not isinstance(body, dict) or body.get("status") in FAILED_STATUSES or not isinstance(body.get("steps"), list):
        raise GeminiError("Gemini did not complete the request", retryable=True)
    return body


def _raise_for_status(response: httpx.Response) -> None:
    if response.status_code in AUTH_FAILURES:
        raise GeminiError("Gemini authentication failed; check GEMINI_API_KEY and project access", 503)
    if response.status_code == 429:
        raise GeminiError("Gemini rate limit or quota exceeded; try again later", 429, fallback=True)
    if response.status_code >= 500:
        raise GeminiError("Gemini temporarily unavailable; try again later", 503, fallback=True, retryable=True)
    if response.is_error:
        raise GeminiError("Gemini rejected the request; check model configuration")


def call_agent(system_prompt: str, inputs: Sequence[Step], tools: Sequence[Mapping[str, Any]],
               allowed: Sequence[str]) -> list[Step]:
    """Một lượt: Gemini phải gọi ít nhất một công cụ trong `allowed` (có thể gọi song song nhiều công cụ).

    Retry/fallback có thể gửi thêm HTTP trong cùng lượt. store=false nên mỗi lần gửi lại nguyên `inputs`.
    """
    def call(key: str, model: str, attempt_timeout: float) -> list[Step]:
        request = {
            "model": model,
            "store": False,
            "system_instruction": system_prompt,
            "input": list(inputs),
            "tools": list(tools),
            "generation_config": {"max_output_tokens": MAX_AGENT_OUTPUT_TOKENS, "thinking_level": "low",
                                  "tool_choice": {"allowed_tools": {"mode": "any", "tools": list(allowed)}}},
        }
        return _post(key, request, timeout=attempt_timeout)["steps"]

    return _with_fallback(call, timeout=AGENT_TIMEOUT_SECONDS)


def request_json[T: BaseModel](system_prompt: str, payload: Mapping[str, Any], response_model: type[T]) -> T:
    """Một request trả JSON đúng schema `response_model` (không dùng công cụ)."""
    def call(key: str, model: str, attempt_timeout: float) -> T:
        request = {
            "model": model,
            "store": False,
            "system_instruction": system_prompt,
            "input": json.dumps(payload, ensure_ascii=False),
            "generation_config": {"max_output_tokens": MAX_OUTPUT_TOKENS, "thinking_level": "minimal"},
            "response_format": {"type": "text", "mime_type": "application/json",
                                "schema": response_model.model_json_schema()},
        }
        text = "".join(block.get("text", "") for step in _post(key, request, timeout=attempt_timeout)["steps"]
                       if step.get("type") == "model_output" for block in step.get("content", []))
        try:
            return response_model.model_validate_json(text)
        except ValueError:
            raise GeminiError("Gemini returned an invalid answer") from None

    return _with_fallback(call)
