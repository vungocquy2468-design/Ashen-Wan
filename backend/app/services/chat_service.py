from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection

from app.api.schemas.chat import ChatResponse
from app.api.schemas.source import Source
from app.rag.citations import format_answer, select_sources
from app.rag.generator import generate
from app.rag.retriever import Item, retrieve

INSUFFICIENT = "Chưa đủ bằng chứng trong dữ liệu hiện có để trả lời câu hỏi này."
MAX_SOURCE_CHARS = 8000
SOURCE_KEYS = ("chunk_id", "table_name", "entity_id", "entity_name", "source_url")


def _is_citable(item: Mapping[str, Any]) -> bool:
    url = urlsplit(item.get("source_url", ""))
    return bool(item.get("text", "").strip()) and url.scheme in ("http", "https") and bool(url.netloc)


def build_sources(items: list[Item]) -> tuple[list[Source], list[dict[str, Any]]]:
    citable = [item for item in items if _is_citable(item)]
    sources = [Source(id=index, **{key: item[key] for key in SOURCE_KEYS}, text=item["text"][:MAX_SOURCE_CHARS])
               for index, item in enumerate(citable, 1)]
    evidence = [{"id": source.id, "entity_name": source.entity_name, "table_name": source.table_name,
                 "level": item.get("level", ""), "infusion": item.get("infusion", ""), "text": source.text}
                for source, item in zip(sources, citable, strict=True)]
    return sources, evidence


def answer_question(connection: Connection, client: QdrantClient, query: str, limit: int = 5,
                    table_name: str | None = None) -> ChatResponse:
    """Tra cứu bằng quy tắc + vector rồi gọi Gemini đúng một lần; không có bằng chứng thì không gọi."""
    retrieved = retrieve(connection, client, query, limit, table_name)
    sources, evidence = build_sources(retrieved["items"])
    result = {"mode": retrieved["mode"], "warnings": retrieved["warnings"]}
    if not sources:
        return ChatResponse(answer=INSUFFICIENT, sources=[], insufficient_evidence=True, **result)
    draft = generate(query, evidence)
    if draft.needs_clarification:
        return ChatResponse(answer=draft.answer, sources=[], insufficient_evidence=True,
                            needs_clarification=True, **result)
    if draft.insufficient_evidence:
        return ChatResponse(answer=INSUFFICIENT, sources=[], insufficient_evidence=True, **result)
    return ChatResponse(answer=format_answer(draft), sources=select_sources(draft, sources),
                        insufficient_evidence=False, **result)
