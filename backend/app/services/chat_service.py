from collections.abc import Mapping
import re
from typing import Any
from urllib.parse import urlsplit

from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection

from app.api.schemas.chat import MAX_HISTORY_TURNS, ChatResponse
from app.api.schemas.source import Source
from app.rag.citations import format_answer, select_sources
from app.rag.generator import generate
from app.rag.retriever import Item, Retrieval, retrieve

INSUFFICIENT = "Chưa đủ bằng chứng trong dữ liệu hiện có để trả lời câu hỏi này."
MAX_SOURCE_CHARS = 8000
SOURCE_KEYS = ("chunk_id", "table_name", "entity_id", "entity_name", "source_url")
MAX_HISTORY_ANSWER_CHARS = 1500

# Câu hỏi về chính bot: chỉ bắt khi có đại từ ngôi thứ hai, để "Rosaria là ai?" vẫn đi tra cứu.
_YOU = r"(?:bạn|mày|cậu|em|bot)"
IDENTITY_ANSWERS = (
    (re.compile(rf"\b{_YOU} (?:là (?:ai|gì)|tên (?:là )?gì)\b|\btên (?:của )?{_YOU} là gì\b"),
     "Tôi là Ashen Wan, trợ lý trả lời câu hỏi về Dark Souls III dựa trên dữ liệu của game."),
    (re.compile(r"\b(?:who are you|what are you|your name)\b"),
     "I'm Ashen Wan, an assistant that answers Dark Souls III questions from the game's data."),
)
# Từ cho biết câu hỏi dựa vào lượt trước: "nó", "cái đó", "còn +10 thì sao", "it", "what about".
FOLLOW_UP = re.compile(r"\b(?:nó|chúng|hắn|đó|này|kia|ấy|thì sao|vậy còn"
                       r"|it|its|that|this|they|them|their|what about|how about)\b")


def _normalize(text: str) -> str:
    """Chữ thường, bỏ dấu câu, gộp khoảng trắng để regex chỉ cần một dấu cách."""
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def identity_answer(query: str) -> str | None:
    text = _normalize(query)
    return next((answer for pattern, answer in IDENTITY_ANSWERS if pattern.search(text)), None)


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


def recent_history(history: list[dict[str, str]] | None) -> list[dict[str, str]]:
    """Tối đa 2 lượt gần nhất, đáp án cắt ngắn để prompt gọn."""
    return [{"question": turn["question"], "answer": turn.get("answer", "")[:MAX_HISTORY_ANSWER_CHARS]}
            for turn in (history or [])[-MAX_HISTORY_TURNS:]]


def _anchored(retrieved: Retrieval) -> bool:
    """Có bằng chứng tìm theo tên đối tượng, không chỉ giống nghĩa."""
    return bool(retrieved["items"]) and retrieved["mode"] != "semantic"


def retrieve_with_history(connection: Connection, client: QdrantClient, query: str, limit: int,
                          table_name: str | None, history: list[dict[str, str]]) -> tuple[Retrieval, str | None]:
    """Tra câu gốc; nếu là câu tiếp nối chưa tìm ra đối tượng thì ghép câu hỏi trước (mới nhất trước).

    Trả kèm câu hỏi trước đã dùng, hoặc None khi câu gốc tự đủ.
    """
    retrieved = retrieve(connection, client, query, limit, table_name)
    if _anchored(retrieved) or not history:
        return retrieved, None
    if retrieved["items"] and not FOLLOW_UP.search(_normalize(query)):
        return retrieved, None  # Câu hỏi chung ("vũ khí nào mạnh nhất?"), không kéo chủ đề cũ vào.
    for turn in reversed(history):
        contextual = retrieve(connection, client, f"{turn['question']}\n{query}", limit, table_name)
        if _anchored(contextual):
            return contextual, turn["question"]
    return retrieved, None


def answer_question(connection: Connection, client: QdrantClient, query: str, limit: int = 5,
                    table_name: str | None = None, *, history: list[dict[str, str]] | None = None) -> ChatResponse:
    """Tra cứu bằng quy tắc + vector rồi gọi Gemini đúng một lần; không có bằng chứng thì không gọi.

    history: tối đa 2 lượt trước trong cùng phiên, để hiểu câu tiếp nối như "nó nặng bao nhiêu?".
    """
    if identity := identity_answer(query):
        return ChatResponse(answer=identity, sources=[], insufficient_evidence=False, mode="structured", warnings=[])
    turns = recent_history(history)
    retrieved, follow_up_of = retrieve_with_history(connection, client, query, limit, table_name, turns)
    sources, evidence = build_sources(retrieved["items"])
    result = {"mode": retrieved["mode"], "warnings": retrieved["warnings"]}
    if not sources:
        return ChatResponse(answer=INSUFFICIENT, sources=[], insufficient_evidence=True, **result)
    draft = generate(query, evidence, history=turns, follow_up_of=follow_up_of)
    if draft.needs_clarification:
        return ChatResponse(answer=draft.answer, sources=[], insufficient_evidence=True,
                            needs_clarification=True, **result)
    if draft.insufficient_evidence:
        return ChatResponse(answer=INSUFFICIENT, sources=[], insufficient_evidence=True, **result)
    return ChatResponse(answer=format_answer(draft), sources=select_sources(draft, sources),
                        insufficient_evidence=False, **result)
