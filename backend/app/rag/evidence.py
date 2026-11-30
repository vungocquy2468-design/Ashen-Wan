"""Gom bằng chứng cho một câu hỏi chat (Phần B5 trong docs/roadmap.md), không gọi LLM.

    pipeline tra cứu (đã chạy) ─┐
    router → planner (câu phức) ─┴→ bằng chứng gộp → bảng chỉ số từ facts

chat_service chỉ gọi gather_evidence() rồi gửi Gemini đúng 1 request; check_answer() kiểm phần chữ
Gemini viết. Planner lỗi thì dùng bằng chứng của pipeline như trước, không làm hỏng câu trả lời.
"""
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
import logging
from time import perf_counter
from typing import Any

from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection

from app.rag.agent.planner import combined_evidence, make_plan
from app.rag.agent.tools import ToolContext
from app.rag.agent.validator import drop_unsupported
from app.rag.retriever import Retrieval
from app.rag.stats import StatRow, stat_row
from app.storage.postgres.repositories import find_query_names, get_facts

logger = logging.getLogger(__name__)

MAX_EVIDENCE = 12  # Bằng chứng gửi Gemini: planner trước, pipeline sau.
MAX_STAT_ROWS = 10


type StatKey = tuple[str, str]  # (table_name, entity_id) của bằng chứng


@dataclass
class Gathered:
    items: list[dict[str, Any]]
    stats: dict[StatKey, StatRow]  # Giữ thứ tự bằng chứng; tối đa MAX_STAT_ROWS dòng.
    agentic: bool = False  # True: planner đã thêm bằng chứng.
    steps: list[str] = field(default_factory=list)  # Trace của planner.


def _plan(connection: Connection, client: QdrantClient | None, query: str):
    """Chạy planner trong savepoint: lỗi SQL của planner không làm hỏng transaction của request."""
    try:
        with connection.begin_nested():
            return make_plan(ToolContext(connection, client), query)
    except Exception:  # Planner chỉ là phần bổ sung; lỗi thì quay về pipeline.
        logger.exception("Planner failed; using retrieval pipeline only")
        return None


def evidence_stats(connection: Connection, items: Sequence[Mapping[str, Any]]) -> dict[StatKey, StatRow]:
    """Dòng chỉ số theo từng đối tượng trong bằng chứng, số liệu đọc thẳng từ bảng facts."""
    facts = get_facts(connection, [(item["table_name"], item["entity_id"]) for item in items])
    rows = {(fact["table_name"], fact["entity_id"]): row for fact in facts
            if (row := stat_row(fact["table_name"], fact["data"]))}
    return dict(list(rows.items())[:MAX_STAT_ROWS])


def gather_evidence(connection: Connection | None, client: QdrantClient | None, query: str,
                    retrieved: Retrieval, *, agentic: bool) -> Gathered:
    """Bằng chứng gửi Gemini và bảng chỉ số. agentic=False: chỉ pipeline, như trước B5."""
    items = list(retrieved["items"])
    if connection is None or not items and not agentic:
        return Gathered(items, {})
    started = perf_counter()
    plan = _plan(connection, client, query) if agentic else None
    items = combined_evidence(plan, items)[:MAX_EVIDENCE]
    # Câu chỉ tìm theo nghĩa (semantic) thường lẫn đối tượng không liên quan: không dựng bảng chỉ số.
    stats = evidence_stats(connection, items) if plan or retrieved["mode"] != "semantic" else {}
    if plan:
        logger.info("Agentic evidence reason=%s names=%s evidence=%d stats=%d ms=%d steps=%s", plan.reason,
                    plan.names, len(items), len(stats), (perf_counter() - started) * 1000, plan.steps)
        return Gathered(items, stats, True, plan.steps)
    return Gathered(items, stats)


def check_answer(connection: Connection | None, answer: str, cited: Mapping[str, Mapping[str, Any]],
                 question: str) -> tuple[str, int]:
    """B4b: bỏ câu có số/tên không có trong bằng chứng đã trích. cited: id -> bằng chứng (kèm chỉ số)."""
    # Chỉ kiểm tên nhiều chữ: tên một chữ trong database phần lớn là từ thường (Fire, Heavy, Souls, Strength…).
    names = [name for name in find_query_names(connection, answer) if " " in name] if connection is not None else []
    return drop_unsupported(answer, list(cited), cited, question, names)
