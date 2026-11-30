"""Lớp tool (Phần B1 trong docs/roadmap.md).

Mỗi tool bọc một hàm tra cứu sẵn có, nhận tham số có cấu trúc (tên, cấp, infusion…) thay vì câu
tự do. Planner bằng code (planner.py) gọi các tool này; Gemini không gọi tool vì mỗi câu chỉ được
1 request. Bằng chứng lưu vào EvidenceStore theo chunk_id. Quy tắc an toàn nằm trong code tool:
không có đúng biến thể thì trả rỗng kèm cảnh báo, không thay bằng cấp/infusion khác.
"""
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from inspect import signature
import re
from typing import Any

from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection

from app.rag.entity_resolution import alias_tokens, resolve_entities
from app.rag.query_intent import (GENERAL_SECTIONS, LEARNING_TOPICS, LOCATION_SECTIONS, LORE_SECTIONS,
                                  SERVICE_SECTIONS, STATS_SECTIONS)
from app.rag.retriever import UPGRADE_TABLES, format_item, semantic_items
from app.storage.postgres.repositories import (find_alias_candidates, find_entity_tables, find_named_chunks,
                                               find_phrase_chunks, find_related_entities, find_similar_name,
                                               find_teaching_chunks, get_upgrade_variants, rank_upgrade_facts)
from app.text import normalize

DEFAULT_LIMIT = 5
MAX_LIMIT = 10
SUMMARY_CHARS = 600
MAX_MATCHES = 5
# Phần thông tin agent muốn đọc -> thứ tự section ưu tiên.
ASPECT_SECTIONS = {"general": GENERAL_SECTIONS, "lore": LORE_SECTIONS, "stats": STATS_SECTIONS,
                   "service": SERVICE_SECTIONS, "location": LOCATION_SECTIONS}
RANKABLE_STATS = {
    "weapons_upgrades": ("physical_damage", "magic_damage", "fire_damage", "lightning_damage", "dark_damage",
                         "bleed_effect", "poison_effect", "frost_effect"),
    "shields_upgrades": ("stability", "physical_reduction", "magic_reduction", "fire_reduction",
                         "lightning_reduction", "dark_reduction"),
}
LEVEL_PATTERN = re.compile(r"^\+?(\d{1,2})$")
# Quan hệ có nghĩa với người hỏi; bỏ upgrade_of/stats_of/view_of (hàng nghìn bản sao của cùng thực thể).
RELATION_KINDS = ("requires_input", "produces", "part_of_set", "uses_gem", "requires_coal", "gift_item",
                  "modifier_source", "modifies_stat", "rank_of", "inherits_requirements")

type Item = dict[str, Any]
type Result = dict[str, Any]


class ToolError(ValueError):
    """Tham số tool không hợp lệ; trả lại cho model dưới dạng {"error": ...} để nó tự sửa."""


class EvidenceStore:
    """Bằng chứng agent đã thu thập. Câu trả lời và validator chỉ được dùng chunk có ở đây."""

    def __init__(self) -> None:
        self.items: dict[str, Item] = {}

    def add(self, items: Iterable[Item]) -> list[Result]:
        added = []
        for item in items:
            self.items.setdefault(item["chunk_id"], item)
            added.append(summarize(item))
        return added


def summarize(item: Item) -> Result:
    """Bản rút gọn gửi model: đủ để đọc và trích dẫn, không gửi toàn bộ văn bản dài."""
    text = item["text"]
    summary = {"chunk_id": item["chunk_id"], "entity": item["entity_name"], "table": item["table_name"],
               "section": item["section"], "text": text[:SUMMARY_CHARS] + ("…" if len(text) > SUMMARY_CHARS else "")}
    if item.get("level"):
        summary |= {"level": item["level"], "infusion": item["infusion"]}
    return summary


@dataclass
class ToolContext:
    connection: Connection
    client: QdrantClient | None = None
    evidence: EvidenceStore = field(default_factory=EvidenceStore)


def _limit(value: int) -> int:
    if not 1 <= value <= MAX_LIMIT:
        raise ToolError(f"limit must be between 1 and {MAX_LIMIT}")
    return value


def _level(value: str) -> str:
    """Nhận '10' hoặc '+10', trả '+10' như metadata trong database."""
    match = LEVEL_PATTERN.match(str(value).strip())
    if not match:
        raise ToolError("level must look like +10")
    return f"+{int(match.group(1))}"


def _canonical(ctx: ToolContext, name: str) -> str:
    """Tên đúng hoa thường như trong database ('claymore' -> 'Claymore'); không có thì giữ nguyên."""
    rows = find_entity_tables(ctx.connection, name)
    return rows[0]["name"] if rows else name


def _evidence(ctx: ToolContext, rows: Iterable[Mapping[str, Any]], **extra: Any) -> Result:
    items = ctx.evidence.add(format_item(row) for row in rows)
    return {"found": bool(items), "evidence": items, **extra}


def resolve_entity(ctx: ToolContext, name: str, table: str | None = None) -> Result:
    """Tên người dùng viết -> tên thực thể có thật. Thử khớp đúng, rồi tên ngắn, rồi gần đúng."""
    if exact := find_entity_tables(ctx.connection, name, table):
        return {"how": "exact", "matches": exact[:MAX_MATCHES]}
    candidates = find_alias_candidates(ctx.connection, alias_tokens(name), table)
    if matches := resolve_entities(name, candidates):
        return {"how": "alias", "matches": [{"name": match.name, "table_name": match.table_name}
                                             for match in matches[:MAX_MATCHES]]}
    if similar := find_similar_name(ctx.connection, name, table):
        return {"how": "similar", "matches": find_entity_tables(ctx.connection, similar, table)[:MAX_MATCHES]}
    return {"how": "none", "matches": [], "message": "No entity with this name; try another spelling"}


def get_entity_info(ctx: ToolContext, name: str, aspect: str = "general", table: str | None = None,
                    limit: int = DEFAULT_LIMIT) -> Result:
    """Thông tin gốc của một thực thể (không gồm dòng nâng cấp). aspect: general|lore|stats|service|location."""
    if aspect not in ASPECT_SECTIONS:
        raise ToolError(f"aspect must be one of {sorted(ASPECT_SECTIONS)}")
    rows = find_named_chunks(ctx.connection, [_canonical(ctx, name)], ASPECT_SECTIONS[aspect], _limit(limit), table)
    return _evidence(ctx, rows)


def list_variants(ctx: ToolContext, name: str) -> Result:
    """Các cấp có thật theo từng infusion, ví dụ {"Heavy": ["+0", ..., "+10"]}."""
    variants: dict[str, list[str]] = {}
    for row in get_upgrade_variants(ctx.connection, [_canonical(ctx, name)]):
        variants.setdefault(row["infusion"], []).append(row["level"])
    for levels in variants.values():
        levels.sort(key=lambda level: int(level))
    return {"found": bool(variants), "variants": variants}


def get_variant_stats(ctx: ToolContext, name: str, level: str, infusion: str) -> Result:
    """Chỉ số của đúng một biến thể. Không có thì trả rỗng, không thay bằng biến thể khác."""
    rows = find_named_chunks(ctx.connection, [_canonical(ctx, name)], STATS_SECTIONS, DEFAULT_LIMIT, None,
                             _level(level), infusion)
    if not rows:
        return {"found": False, "evidence": [],
                "warning": "This exact level/infusion does not exist; use list_variants, do not substitute"}
    return _evidence(ctx, rows)


def find_teachers(ctx: ToolContext, topic: str, limit: int = DEFAULT_LIMIT) -> Result:
    """NPC dạy hoặc bán một nhóm phép: pyromancy, sorcery hoặc miracles."""
    topics = {item.name: item for item in LEARNING_TOPICS}
    if topic not in topics:
        raise ToolError(f"topic must be one of {sorted(topics)}")
    return _evidence(ctx, find_teaching_chunks(ctx.connection, topics[topic], _limit(limit)))


def search_text(ctx: ToolContext, query: str, table: str | None = None, limit: int = DEFAULT_LIMIT) -> Result:
    """Tìm theo nghĩa (vector) khi chưa biết tên, ví dụ 'halberd associated with Velka'."""
    if ctx.client is None:
        raise ToolError("search_text is not available without the vector store")
    return _evidence(ctx, semantic_items(ctx.connection, ctx.client, query, _limit(limit), table))


def rank_variants(ctx: ToolContext, stat: str, level: str, infusion: str,
                  table: str = "weapons_upgrades", limit: int = DEFAULT_LIMIT) -> Result:
    """Top biến thể theo một chỉ số, ví dụ vũ khí Heavy +10 có physical_damage cao nhất."""
    if table not in UPGRADE_TABLES:
        raise ToolError(f"table must be one of {list(UPGRADE_TABLES)}")
    if stat not in RANKABLE_STATS[table]:
        raise ToolError(f"stat must be one of {list(RANKABLE_STATS[table])}")
    rows = rank_upgrade_facts(ctx.connection, table, stat, _level(level), infusion, _limit(limit))
    return _evidence(ctx, rows, ranked_by=stat)


def related_entities(ctx: ToolContext, name: str, limit: int = MAX_LIMIT) -> Result:
    """Thực thể liên quan qua bảng relations, ví dụ Moonlight Greatsword cần Soul of Consumed Oceiros."""
    lowered, related = name.strip().lower(), []
    for row in find_related_entities(ctx.connection, name, RELATION_KINDS, _limit(limit)):
        incoming = row["from_name"].lower() != lowered
        other, table = (row["from_name"], row["from_table"]) if incoming else (row["to_name"], row["to_table"])
        if other.lower() != lowered:  # Bỏ quan hệ giữa các bản của cùng một tên.
            related.append({"relation": row["relation"], "direction": "in" if incoming else "out",
                            "name": other, "table_name": table})
    return {"found": bool(related), "related": related}


def find_mentions(ctx: ToolContext, name: str, table: str | None = None, limit: int = DEFAULT_LIMIT) -> Result:
    """Chunk của thực thể KHÁC nhắc đúng tên này, ví dụ boss có Soul of Consumed Oceiros trong item_drops."""
    rows = find_phrase_chunks(ctx.connection, normalize(name), (), _limit(limit) + MAX_LIMIT, table)
    others = [row for row in rows if row["metadata"].get("entity_name", "").lower() != name.strip().lower()]
    return _evidence(ctx, others[:limit])


TOOLS: dict[str, Callable[..., Result]] = {tool.__name__: tool for tool in (
    resolve_entity, get_entity_info, list_variants, get_variant_stats, find_teachers, search_text, rank_variants,
    related_entities, find_mentions,
)}


def run_tool(ctx: ToolContext, name: str, arguments: Mapping[str, Any]) -> Result:
    """Gọi tool theo tên mà model chọn. Lỗi tham số trả {"error": ...} thay vì làm hỏng cả lượt."""
    tool = TOOLS.get(name)
    if tool is None:
        return {"error": f"Unknown tool {name!r}; available: {sorted(TOOLS)}"}
    try:
        signature(tool).bind(ctx, **arguments)  # Thiếu/thừa tham số: báo lỗi trước khi chạy.
    except TypeError as error:
        return {"error": f"Invalid arguments for {name}: {error}"}
    try:
        return tool(ctx, **arguments)
    except ToolError as error:
        return {"error": str(error)}
