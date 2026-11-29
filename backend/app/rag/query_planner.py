from collections.abc import Collection, Iterable, Mapping
from functools import lru_cache
import logging
from pathlib import Path
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr
from sqlalchemy.engine import Connection

from app.api.schemas.chat import ClarificationOption
from app.rag.entity_resolution import name_phrase, resolve_entities
from app.rag.generator import request_json
from app.rag.query_intent import learning_topic
from app.rag.search_query import INFUSION_NAMES, SearchQuery, normalize, parse_query
from app.storage.postgres.repositories import find_query_names, get_planner_context

logger = logging.getLogger(__name__)

NUMBER_PATTERN = re.compile(r"(?<!\w)\+?\d+(?:[.,]\d+)?(?!\w)")

type EntityKey = tuple[str | None, str]


class PlannedSearch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=4000)
    table_name: str | None
    entity_ids: list[str] = Field(max_length=5)


class QueryPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    action: Literal["retrieve", "clarify", "insufficient_evidence"]
    resolved_question: str = Field(max_length=4000)
    search_queries: list[PlannedSearch] = Field(max_length=3)
    clarifying_question: str | None = Field(max_length=1000)
    options: list[ClarificationOption] = Field(max_length=3)
    reason: str = Field(min_length=1, max_length=500)
    # {(table_name, entity_id): name} đã đưa cho model; entity_ids chỉ loại những danh tính trong đây.
    _offered_entities: dict[EntityKey, str] = PrivateAttr(default_factory=dict)

    @property
    def offered_entities(self) -> dict[EntityKey, str]:
        return self._offered_entities

    @offered_entities.setter
    def offered_entities(self, value: Mapping[EntityKey, str] | Iterable[EntityKey]) -> None:
        self._offered_entities = dict(value) if isinstance(value, Mapping) else dict.fromkeys(value, "")


@lru_cache(maxsize=1)
def planner_prompt() -> str:
    return Path(__file__).with_name("prompts").joinpath("query_planner.md").read_text(encoding="utf-8")


def plan_question(connection: Connection, query: str, table_name: str | None = None) -> QueryPlan | None:
    """Chỉ gọi Gemini khi quy tắc không nhận ra đối tượng nào; trả None để tra cứu câu gốc.

    Quy tắc đã xử lý: tên đầy đủ, cấp/infusion, tên gọi ngắn/mơ hồ, chủ đề học phép và
    cụm tên không có bản ghi riêng. Bỏ qua planner ở các câu này giúp ít lỗi và tiết kiệm hạn mức.
    """
    original_names = find_query_names(connection, query, table_name)
    parsed = parse_query(query, original_names)
    if parsed.warnings or parsed.names or parsed.level is not None or learning_topic(query):
        return None
    context = get_planner_context(connection, query, table_name)
    if table_name and table_name not in context["allowed_tables"]:
        raise ValueError("Unknown table_name")
    if resolve_entities(query, context["candidates"]) or name_phrase(query, context["candidates"]):
        return None
    payload = {"question": query, "history": [], **context, "table_name": table_name,
               "retrieval_feedback": None, "plan_feedback": None}
    plan = request_json(planner_prompt(), payload, QueryPlan)
    error = plan_error(connection, query, table_name, context, original_names, plan)
    if error:
        # Sửa đúng một lượt theo lỗi cụ thể; không lặp retry.
        feedback = {"error": error, "rejected_plan": plan.model_dump(mode="json")}
        plan = request_json(planner_prompt(), {**payload, "plan_feedback": feedback}, QueryPlan)
        error = plan_error(connection, query, table_name, context, original_names, plan)
    if error:
        # Không dùng kế hoạch sai; nhánh quy tắc tra cứu câu gốc và tự hỏi lại khi mơ hồ.
        logger.warning("Planner plan rejected after repair: %s; using original question", error)
        return None
    plan.offered_entities = {(row["table_name"], row["entity_id"]): row["name"] for row in context["candidates"]}
    return plan


def inserted_names(connection: Connection, search: PlannedSearch, known_names: Iterable[str],
                   names: Iterable[str] | None = None) -> set[str]:
    # Chỉ tên trong phạm vi bảng của truy vấn mới là danh tính; tên bảng khác trùng chữ là mô tả.
    if names is None:
        names = find_query_names(connection, search.query, search.table_name)
    known = {normalize(name) for name in known_names}
    return {name for name in parse_query(search.query, names).names
            if normalize(name) not in INFUSION_NAMES and normalize(name) not in known}


def _clarification_error(plan: QueryPlan, choices: Collection[tuple[str, str]]) -> str | None:
    if (plan.search_queries or not plan.clarifying_question
            or any((option.table_name, option.name) not in choices for option in plan.options)):
        return "Gemini returned an invalid clarification plan"
    if plan.options:
        # Không bắt người dùng chọn đối tượng; tra cứu tất cả. Chỉ hỏi lại khi câu không có đối tượng nào.
        return "Do not ask the user to choose between entities; retrieve evidence for all of them instead"
    return None


def _references_unknown(search: PlannedSearch, table_name: str | None, allowed: Collection[str],
                        ids: Collection[EntityKey]) -> bool:
    return (normalize(search.query) in allowed
            or (search.table_name is not None and search.table_name not in allowed)
            or (bool(table_name) and search.table_name not in (None, table_name))
            or any((search.table_name, identifier) not in ids for identifier in search.entity_ids))


def _changes_variant(original: SearchQuery, planned: SearchQuery) -> bool:
    # Planner không được thêm/đổi cấp hoặc infusion, ví dụ "dark sorceries" thành infusion Dark.
    return bool(planned.level or planned.infusion) and (planned.level, planned.infusion) != (
        original.level, original.infusion)


def plan_error(connection: Connection, query: str, table_name: str | None, context: Mapping[str, Any],
               original_names: Iterable[str], plan: QueryPlan) -> str | None:
    candidates = context["candidates"]
    if plan.action == "clarify":
        return _clarification_error(plan, {(row["table_name"], row["name"]) for row in candidates})
    # Chưa tra cứu nên planner không được kết luận dữ liệu thiếu.
    if (plan.action != "retrieve" or not plan.search_queries or not plan.resolved_question
            or plan.clarifying_question is not None or plan.options):
        return "Gemini returned an invalid retrieval plan"
    allowed = set(context["allowed_tables"])
    ids = {(row["table_name"], row["entity_id"]) for row in candidates}
    original_names = list(original_names)
    known_names = {*original_names, *(row["name"] for row in candidates)}
    search_names = []
    for search in plan.search_queries:
        if _references_unknown(search, table_name, allowed, ids):
            return "Gemini returned an invalid table or entity reference"
        names = find_query_names(connection, search.query, search.table_name)
        if inserted := inserted_names(connection, search, known_names, names):
            return "Gemini inserted an entity absent from the question context: " + ", ".join(sorted(inserted))
        search_names.append(names)
    original = parse_query(query, original_names)
    if any(_changes_variant(original, parse_query(search.query, names))
           for search, names in zip(plan.search_queries, search_names, strict=True)):
        return "Gemini changed variant conditions (upgrade level or infusion) in the question"
    planned_numbers = NUMBER_PATTERN.findall(" ".join(search.query for search in plan.search_queries))
    if set(NUMBER_PATTERN.findall(query)) != set(planned_numbers):
        return "Gemini changed numeric conditions in the question"
    return None
