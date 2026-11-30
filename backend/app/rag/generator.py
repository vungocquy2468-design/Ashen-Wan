from collections.abc import Mapping
from functools import lru_cache
import json
import logging
from pathlib import Path
from typing import Annotated, Any

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.config import settings

logger = logging.getLogger(__name__)

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_API_REVISION = "2026-05-20"
GEMINI_TIMEOUT_SECONDS = 30
MAX_OUTPUT_TOKENS = 2048
AUTH_FAILURES = frozenset({401, 403})


class GeminiError(Exception):
    def __init__(self, message: str, status_code: int = 502, *, fallback: bool = False) -> None:
        super().__init__(message)
        self.status_code = status_code
        # True: lỗi do model đang hết hạn mức/quá tải, model dự phòng có thể trả lời.
        self.fallback = fallback


class GeneratedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    answer: str = Field(min_length=1, max_length=12000)
    # Câu so sánh/nhiều bước cần trích nhiều đối tượng cùng lúc.
    citations: list[Annotated[int, Field(ge=1)]] = Field(max_length=10)
    insufficient_evidence: bool
    # True: câu hỏi không nêu đối tượng nào ("cái đó dùng ở đâu?"); answer là câu hỏi lại người dùng.
    needs_clarification: bool = False


@lru_cache(maxsize=1)
def answer_prompt() -> str:
    return Path(__file__).with_name("prompts").joinpath("answer.md").read_text(encoding="utf-8")


def generate(query: str, evidence: list[dict[str, Any]], *, history: list[dict[str, str]] | None = None,
             follow_up_of: str | None = None) -> GeneratedAnswer:
    # history chỉ để hiểu "nó", "cái đó"; follow_up_of là câu hỏi trước mà backend đã dùng để tra bằng chứng.
    # Trường rỗng bị bỏ; evidence dài đặt cuối.
    payload = {"question": query, "history": history or None, "follow_up_of": follow_up_of, "evidence": evidence}
    return request_json(answer_prompt(), {key: value for key, value in payload.items() if value is not None},
                        GeneratedAnswer)


def models() -> list[str]:
    # Model chính trước; model dự phòng (nếu cấu hình và khác) dùng khi model chính hết hạn mức/quá tải.
    fallback = settings.gemini_fallback_model.strip()
    return [settings.gemini_model] + ([fallback] if fallback and fallback != settings.gemini_model else [])


def request_json[T: BaseModel](system_prompt: str, payload: Mapping[str, Any], response_model: type[T]) -> T:
    key = settings.gemini_api_key.get_secret_value().strip()
    if not key:
        raise GeminiError("Set GEMINI_API_KEY in the project .env and recreate backend", 503)
    *primary, last = models()
    for model in primary:
        try:
            return call_model(key, model, system_prompt, payload, response_model)
        except GeminiError as error:
            # Chỉ chuyển model khi hết hạn mức/quá tải; lỗi key, cấu hình hoặc timeout thì báo ngay.
            if not error.fallback:
                raise
            logger.warning("Gemini model %s returned %s; using fallback model", model, error.status_code)
    return call_model(key, last, system_prompt, payload, response_model)


def _raise_for_status(response: httpx.Response) -> None:
    if response.status_code in AUTH_FAILURES:
        raise GeminiError("Gemini authentication failed; check GEMINI_API_KEY and project access", 503)
    if response.status_code == 429:
        raise GeminiError("Gemini rate limit or quota exceeded; try again later", 429, fallback=True)
    if response.status_code >= 500:
        raise GeminiError("Gemini temporarily unavailable; try again later", 503, fallback=True)
    if response.is_error:
        raise GeminiError("Gemini rejected the request; check model configuration")


def _output_text(body: Mapping[str, Any]) -> str:
    if body["status"] != "completed":
        raise GeminiError("Gemini did not complete the answer")
    return "".join(block["text"] for step in body["steps"] if step["type"] == "model_output"
                   for block in step["content"] if block["type"] == "text")


def call_model[T: BaseModel](key: str, model: str, system_prompt: str, payload: Mapping[str, Any],
                             response_model: type[T]) -> T:
    request = {
        "model": model,
        "store": False,
        "system_instruction": system_prompt,
        "input": json.dumps(payload, ensure_ascii=False),
        "generation_config": {"max_output_tokens": MAX_OUTPUT_TOKENS, "thinking_level": "minimal"},
        "response_format": {"type": "text", "mime_type": "application/json",
                            "schema": response_model.model_json_schema()},
    }
    try:
        with httpx.Client(timeout=GEMINI_TIMEOUT_SECONDS, trust_env=False) as client:
            response = client.post(GEMINI_URL, headers={"x-goog-api-key": key, "Api-Revision": GEMINI_API_REVISION},
                                   json=request)
        _raise_for_status(response)
        return response_model.model_validate_json(_output_text(response.json()))
    except httpx.TimeoutException:
        raise GeminiError("Gemini timed out; try again later", 504) from None
    except httpx.HTTPError:
        raise GeminiError("Cannot connect to Gemini; try again later", 503) from None
    except (ValueError, KeyError, TypeError):
        raise GeminiError("Gemini returned an invalid answer") from None
