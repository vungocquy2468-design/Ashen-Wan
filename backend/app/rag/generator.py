"""Gọi Gemini qua REST Interactions API (httpx, không SDK).

- call_agent(): một lượt của agent: gửi lịch sử + khai báo công cụ, Gemini BẮT BUỘC gọi một công cụ
  trong danh sách cho phép (tool_choice mode "any"). Trả các step để vòng lặp gửi lại nguyên văn.
- request_json(): một lượt trả JSON theo schema (dùng cho bộ chấm offline).

Cả hai chỉ chuyển sang model dự phòng khi model chính hết hạn mức/quá tải (429/503).
"""
from collections.abc import Callable, Mapping, Sequence
import json
import logging
from typing import Any

import httpx
from pydantic import BaseModel

from app.config import settings

logger = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_API_REVISION = "2026-05-20"
GEMINI_TIMEOUT_SECONDS = 30
MAX_OUTPUT_TOKENS = 2048
AUTH_FAILURES = frozenset({401, 403})
FAILED_STATUSES = frozenset({"failed", "cancelled", "incomplete"})

type Step = dict[str, Any]


class GeminiError(Exception):
    def __init__(self, message: str, status_code: int = 502, *, fallback: bool = False) -> None:
        super().__init__(message)
        self.status_code = status_code
        # True: lỗi do model đang hết hạn mức/quá tải, model dự phòng có thể trả lời.
        self.fallback = fallback


def models() -> list[str]:
    # Model chính trước; model dự phòng (nếu cấu hình và khác) dùng khi model chính hết hạn mức/quá tải.
    fallback = settings.gemini_fallback_model.strip()
    return [settings.gemini_model] + ([fallback] if fallback and fallback != settings.gemini_model else [])


def _with_fallback[T](call: Callable[[str, str], T]) -> T:
    key = settings.gemini_api_key.get_secret_value().strip()
    if not key:
        raise GeminiError("Set GEMINI_API_KEY in the project .env and recreate backend", 503)
    *primary, last = models()
    for model in primary:
        try:
            return call(key, model)
        except GeminiError as error:
            # Chỉ chuyển model khi hết hạn mức/quá tải; lỗi key, cấu hình hoặc timeout thì báo ngay.
            if not error.fallback:
                raise
            logger.warning("Gemini model %s returned %s; using fallback model", model, error.status_code)
    return call(key, last)


def _post(key: str, request: Mapping[str, Any]) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=GEMINI_TIMEOUT_SECONDS, trust_env=False) as client:
            response = client.post(GEMINI_URL, headers={"x-goog-api-key": key, "Api-Revision": GEMINI_API_REVISION},
                                   json=request)
        _raise_for_status(response)
        body = response.json()
    except httpx.TimeoutException:
        raise GeminiError("Gemini timed out; try again later", 504) from None
    except httpx.HTTPError:
        raise GeminiError("Cannot connect to Gemini; try again later", 503) from None
    except ValueError:
        raise GeminiError("Gemini returned an invalid response") from None
    if not isinstance(body, dict) or body.get("status") in FAILED_STATUSES or not isinstance(body.get("steps"), list):
        raise GeminiError("Gemini did not complete the request")
    return body


def _raise_for_status(response: httpx.Response) -> None:
    if response.status_code in AUTH_FAILURES:
        raise GeminiError("Gemini authentication failed; check GEMINI_API_KEY and project access", 503)
    if response.status_code == 429:
        raise GeminiError("Gemini rate limit or quota exceeded; try again later", 429, fallback=True)
    if response.status_code >= 500:
        raise GeminiError("Gemini temporarily unavailable; try again later", 503, fallback=True)
    if response.is_error:
        raise GeminiError("Gemini rejected the request; check model configuration")


def call_agent(system_prompt: str, inputs: Sequence[Step], tools: Sequence[Mapping[str, Any]],
               allowed: Sequence[str]) -> list[Step]:
    """Một request: Gemini phải gọi ít nhất một công cụ trong `allowed` (có thể gọi song song nhiều công cụ).

    store=false nên không có lịch sử phía Google: `inputs` là toàn bộ cuộc hội thoại của câu hỏi này.
    """
    def call(key: str, model: str) -> list[Step]:
        request = {
            "model": model,
            "store": False,
            "system_instruction": system_prompt,
            "input": list(inputs),
            "tools": list(tools),
            "generation_config": {"max_output_tokens": MAX_OUTPUT_TOKENS, "thinking_level": "low",
                                  "tool_choice": {"allowed_tools": {"mode": "any", "tools": list(allowed)}}},
        }
        return _post(key, request)["steps"]

    return _with_fallback(call)


def request_json[T: BaseModel](system_prompt: str, payload: Mapping[str, Any], response_model: type[T]) -> T:
    """Một request trả JSON đúng schema `response_model` (không dùng công cụ)."""
    def call(key: str, model: str) -> T:
        request = {
            "model": model,
            "store": False,
            "system_instruction": system_prompt,
            "input": json.dumps(payload, ensure_ascii=False),
            "generation_config": {"max_output_tokens": MAX_OUTPUT_TOKENS, "thinking_level": "minimal"},
            "response_format": {"type": "text", "mime_type": "application/json",
                                "schema": response_model.model_json_schema()},
        }
        text = "".join(block.get("text", "") for step in _post(key, request)["steps"]
                       if step.get("type") == "model_output" for block in step.get("content", []))
        try:
            return response_model.model_validate_json(text)
        except ValueError:
            raise GeminiError("Gemini returned an invalid answer") from None

    return _with_fallback(call)
