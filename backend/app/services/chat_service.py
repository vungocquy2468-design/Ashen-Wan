from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection

from app.api.schemas.chat import ChatResponse
from app.api.schemas.source import Source
from app.rag.citations import format_answer, select_sources
from app.rag.generator import generate
from app.rag.query_planner import EntityKey, PlannedSearch, QueryPlan, plan_question
from app.rag.retriever import Item, Retrieval, interleave, retrieve
from app.rag.search_query import contains_name, normalize

INSUFFICIENT = "Chưa đủ bằng chứng trong dữ liệu hiện có để trả lời câu hỏi này."
MAX_SOURCE_CHARS = 8000
SOURCE_KEYS = ("chunk_id", "table_name", "entity_id", "entity_name", "source_url")

type Offered = Mapping[EntityKey, str]


def locked_query(search: PlannedSearch, offered: Offered) -> str:
    # Thêm tên đầy đủ đã khóa nếu planner viết thiếu (mất dấu phẩy), để tra cứu không hỏi lại (C33).
    names = dict.fromkeys(offered.get((search.table_name, identifier), "") for identifier in search.entity_ids)
    text = normalize(search.query)
    missing = [name for name in names if name and not contains_name(text, normalize(name))]
    return "; ".join(missing) + ": " + search.query if missing else search.query


def locked_items(items: list[Item], search: PlannedSearch, offered: Offered, query: str) -> list[Item]:
    # entity_ids chọn giữa các danh tính planner đã thấy; không loại đáp án planner chưa biết
    # (C59) hoặc thực thể người dùng nêu đủ tên (C72).
    locked = {(search.table_name, identifier) for identifier in search.entity_ids}
    text = normalize(query)
    return [item for item in items if (key := (item["table_name"], item["entity_id"])) in locked
            or key not in offered or contains_name(text, normalize(item["entity_name"]))]


def retrieve_planned(connection: Connection, client: QdrantClient, query: str, plan: QueryPlan, limit: int,
                     table_name: str | None) -> Retrieval:
    results = []
    for search in plan.search_queries:
        result = retrieve(connection, client, locked_query(search, plan.offered_entities), limit,
                          table_name or search.table_name)
        if search.entity_ids:
            result["items"] = locked_items(result["items"], search, plan.offered_entities, query)
        results.append(result)
    # Câu gốc qua nhánh quy tắc là bằng chứng dự phòng khi planner chọn sai mục tiêu (C59);
    # bỏ qua nếu nhánh này có cảnh báo để không lấn kế hoạch đã kiểm tra.
    backup = retrieve(connection, client, query, limit, table_name)
    groups = [result["items"] for result in results] + ([] if backup["warnings"] else [backup["items"]])
    modes = {result["mode"] for result in results}
    return {"items": interleave(groups, limit), "limit": limit,
            "mode": modes.pop() if len(modes) == 1 else "hybrid",
            "warnings": list(dict.fromkeys(warning for result in results for warning in result["warnings"]))}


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
    plan = plan_question(connection, query, table_name)
    if plan and plan.action == "clarify":
        # Chỉ còn trường hợp câu không có đối tượng nào xác định được (ví dụ "Cái đó dùng ở đâu?").
        return ChatResponse(answer=plan.clarifying_question, sources=[], insufficient_evidence=True,
                            mode="structured", warnings=[], needs_clarification=True)
    retrieved = (retrieve_planned(connection, client, query, plan, limit, table_name) if plan
                 else retrieve(connection, client, query, limit, table_name))
    sources, evidence = build_sources(retrieved["items"])
    result = {"mode": retrieved["mode"], "warnings": retrieved["warnings"]}
    insufficient = ChatResponse(answer=INSUFFICIENT, sources=[], insufficient_evidence=True, **result)
    if not sources:
        return insufficient
    draft = generate(query, evidence)
    if draft.insufficient_evidence:
        return insufficient
    return ChatResponse(answer=format_answer(draft), sources=select_sources(draft, sources),
                        insufficient_evidence=False, **result)
