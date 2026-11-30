"""Planner bằng code (Phần B3b trong docs/roadmap.md).

Mỗi câu chỉ được 1 request Gemini, nên CODE chọn và chạy tool, không phải model. Router (B2) cho
lý do; mỗi lý do có một kế hoạch cố định:

    comparison / multiple_entities → thông tin + chỉ số của TỪNG đối tượng
    ranking                        → rank_variants theo chỉ số, cấp, infusion đọc từ câu hỏi
    multi_step                     → đối tượng đầu → quan hệ (relations) → chunk nhắc tên → vị trí

Câu đơn hoặc kế hoạch không tìm được gì trả None: bên gọi dùng pipeline tra cứu hiện tại.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
import re
from typing import Any

from app.rag.agent.router import route
from app.rag.agent.tools import EvidenceStore, ToolContext, run_tool
from app.rag.entity_resolution import alias_tokens, resolve_entities
from app.rag.query_intent import LORE_SECTIONS, SERVICE_SECTIONS, STATS_SECTIONS, learning_topic, section_priority
from app.rag.retriever import STATS_QUESTION, pick_variants
from app.rag.search_query import INFUSION_NAMES, INFUSION_PATTERNS, LEVEL_PATTERN, parse_query
from app.storage.postgres.repositories import find_alias_candidates, find_query_names, get_upgrade_variants
from app.text import intent_text, normalize, term_pattern

MAX_ENTITIES = 4  # Giới hạn số đối tượng mỗi câu để bằng chứng không quá dài.
MAX_RELATED = 3
DEFAULT_INFO_LIMIT = 5
VARIANT_INFO_LIMIT = 2  # Câu nêu cấp/infusion: chỉ số nằm ở biến thể, thông tin chung chỉ cần ít.
RANK_LIMIT = 5
DEFAULT_RANK_LEVEL = "+10"
WHERE_QUESTION = re.compile(r"\b(?:o dau|khu vuc|vi tri|where|location)\b")
SHIELD_WORDS = re.compile(r"\b(?:khien|shields?)\b")
BOSS_WORDS = re.compile(r"\bboss\w*\b")
# Từ trong câu → chỉ số để xếp hạng; không khớp thì dùng mặc định của bảng.
# Khớp trên chữ CÒN dấu: bỏ dấu thì "tối" trùng "tôi", "độc" trùng "đọc", "sét" trùng "set".
RANK_STATS = {
    "weapons_upgrades": (("magic", "magic_damage"), ("fire|lửa", "fire_damage"), ("lightning|sét", "lightning_damage"),
                         ("dark|bóng tối", "dark_damage"), ("bleed|chảy máu", "bleed_effect"),
                         ("poison|độc", "poison_effect"), ("frost|băng", "frost_effect")),
    "shields_upgrades": (("magic", "magic_reduction"), ("fire|lửa", "fire_reduction"),
                         ("lightning|sét", "lightning_reduction"), ("dark|bóng tối", "dark_reduction"),
                         ("physical|vật lý", "physical_reduction")),
}
DEFAULT_RANK_STAT = {"weapons_upgrades": "physical_damage", "shields_upgrades": "stability"}


@dataclass
class Plan:
    reason: str
    names: list[str]
    steps: list[str] = field(default_factory=list)  # Trace: tool đã chạy và số bằng chứng.
    evidence: EvidenceStore = field(default_factory=EvidenceStore)


def recognized_names(connection, query: str) -> list[str]:
    """Tên thực thể trong câu: khớp đúng tên đầy đủ, cộng tên ngắn của NPC còn lại (K5).

    "Karla và Cornyx…": Karla khớp đúng; bỏ Karla khỏi câu rồi mới tìm tên ngắn, nên Cornyx
    vẫn được nhận là Cornyx of the Great Swamp.
    """
    exact = [name for name in parse_query(query, find_query_names(connection, query)).names
             if normalize(name) not in INFUSION_NAMES]
    rest = normalize(query)
    for name in exact:
        rest = re.sub(term_pattern(normalize(name)), " ", rest)
    matches = resolve_entities(rest, find_alias_candidates(connection, alias_tokens(rest)))
    return list(dict.fromkeys(exact + [match.name for match in matches if match.table_name == "npcs"]))


def _call(ctx: ToolContext, plan: Plan, tool: str, **arguments: Any) -> dict[str, Any]:
    result = run_tool(ctx, tool, arguments)
    shown = ", ".join(f"{key}={value}" for key, value in arguments.items())
    outcome = result.get("error") or f"{len(result.get('evidence', result.get('related', [])))} kết quả"
    plan.steps.append(f"{tool}({shown}) → {outcome}")
    return result


def _aspect(query: str, level: str | None, infusion: str | None) -> str:
    sections = section_priority(query, level, infusion)
    return {SERVICE_SECTIONS: "service", LORE_SECTIONS: "lore", STATS_SECTIONS: "stats"}.get(sections, "general")


def _entities(ctx: ToolContext, plan: Plan, query: str) -> None:
    """So sánh / nhiều đối tượng: tra từng đối tượng, kèm chỉ số biến thể khi câu hỏi cần."""
    parsed = parse_query(query, plan.names)  # Lấy cấp/infusion dùng chung, kể cả khi có cảnh báo nhiều tên.
    asks_stats = parsed.level or parsed.infusion or STATS_QUESTION.search(intent_text(query))
    aspect = _aspect(query, parsed.level, parsed.infusion)
    names = plan.names[:MAX_ENTITIES]
    if asks_stats:
        # Biến thể của mọi đối tượng đứng đầu bằng chứng: đặt sau nhiều đoạn thông tin chung thì
        # Gemini (Flash-Lite) có lúc bỏ sót số của đối tượng thứ hai.
        for name in names:
            variants = get_upgrade_variants(ctx.connection, [name])
            for level, infusion in pick_variants(variants, parsed.level, parsed.infusion):
                _call(ctx, plan, "get_variant_stats", name=name, level=level, infusion=infusion)
    for name in names:
        _call(ctx, plan, "get_entity_info", name=name, aspect=aspect,
              limit=VARIANT_INFO_LIMIT if parsed.level or parsed.infusion else DEFAULT_INFO_LIMIT)


def _ranking(ctx: ToolContext, plan: Plan, query: str) -> None:
    """Xếp hạng: chỉ số, cấp, infusion đọc từ câu; thiếu thì dùng mặc định và ghi vào trace."""
    text, lowered = intent_text(query), normalize(query)
    table = "shields_upgrades" if SHIELD_WORDS.search(text) else "weapons_upgrades"
    stat = next((key for words, key in RANK_STATS[table] if re.search(rf"(?<!\w)(?:{words})(?!\w)", lowered)),
                DEFAULT_RANK_STAT[table])
    levels = LEVEL_PATTERN.findall(lowered)
    level = f"+{int(levels[0])}" if levels else DEFAULT_RANK_LEVEL
    infusion = next((name for name, pattern in INFUSION_PATTERNS.items() if pattern.search(lowered)), "Physical")
    _call(ctx, plan, "rank_variants", stat=stat, level=level, infusion=infusion, table=table, limit=RANK_LIMIT)


def _multi_step(ctx: ToolContext, plan: Plan, query: str) -> None:
    """Nhiều bước: đối tượng đầu → quan hệ → ai/đâu nhắc tới nó → thông tin (vị trí nếu câu hỏi "ở đâu")."""
    text = intent_text(query)
    aspect = "location" if WHERE_QUESTION.search(text) else "general"
    if not plan.names:
        # "Ai dạy pyromancy và người đó ở đâu?": bước 1 là tìm người dạy theo nhóm phép.
        if topic := learning_topic(query):
            teachers = _call(ctx, plan, "find_teachers", topic=topic.name)
            for name in dict.fromkeys(item["entity"] for item in teachers.get("evidence", [])):
                _call(ctx, plan, "get_entity_info", name=name, aspect=aspect, table="npcs")
        return
    first = plan.names[0]
    _call(ctx, plan, "get_entity_info", name=first, aspect="general")
    table = "bosses" if BOSS_WORDS.search(text) else None
    for related in _call(ctx, plan, "related_entities", name=first).get("related", [])[:MAX_RELATED]:
        _call(ctx, plan, "get_entity_info", name=related["name"], aspect="general", table=related["table_name"])
        mentions = _call(ctx, plan, "find_mentions", name=related["name"], table=table, limit=3)
        for name in dict.fromkeys(item["entity"] for item in mentions.get("evidence", [])):
            _call(ctx, plan, "get_entity_info", name=name, aspect=aspect)


PLANS: dict[str, Callable[[ToolContext, Plan, str], None]] = {
    "multiple_entities": _entities, "comparison": _entities, "ranking": _ranking, "multi_step": _multi_step,
}


def combined_evidence(plan: Plan | None, pipeline_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Bằng chứng gửi Gemini: của planner trước, rồi của pipeline hiện tại (bỏ trùng chunk_id).

    Planner bổ sung chứ không thay pipeline, nên không tệ hơn pipeline: "bộ giáp nào có Pharis's Hat
    và leather armor" — planner tra từng món, còn pipeline đã tìm đúng Leather Set.
    """
    if plan is None:
        return list(pipeline_items)
    planned = list(plan.evidence.items.values())
    seen = {item["chunk_id"] for item in planned}
    return planned + [item for item in pipeline_items if item["chunk_id"] not in seen]


def make_plan(ctx: ToolContext, query: str) -> Plan | None:
    """Chạy kế hoạch theo router. None: câu đơn hoặc không tìm được bằng chứng → dùng pipeline hiện tại."""
    names = recognized_names(ctx.connection, query)
    decision = route(query, names)
    if not decision.use_agent:
        return None
    plan = Plan(decision.reason, names, evidence=ctx.evidence)
    PLANS[decision.reason](ctx, plan, query)
    return plan if plan.evidence.items else None
