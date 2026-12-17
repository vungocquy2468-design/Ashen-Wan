from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from itertools import zip_longest
import re
from typing import Any, Literal, TypedDict

from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection

from app.rag.embeddings import encode
from app.rag.entity_resolution import alias_tokens, expand_query, is_service_query, name_phrase, resolve_entities
from app.rag.query_intent import LOCATION_SECTIONS, learning_topic, section_priority
from app.rag.search_query import INFUSION_NAMES, SearchQuery, intent_text, normalize, parse_query
from app.storage.postgres.repositories import (UPGRADE_TABLES, find_alias_candidates, find_bosses_dropping,
                                               find_named_chunks,
                                               find_phrase_chunks, find_query_names, find_similar_name,
                                               find_teaching_chunks, get_chunks_by_ids, get_upgrade_variants)
from app.storage.qdrant.collections import ensure_collection
from app.storage.qdrant.vector_store import content_hash, search_vectors


# Nhánh nâng cấp không phải infusion; dùng làm mặc định khi người dùng không nêu infusion.
STANDARD_PATHS = ("physical", "default", "unique", "boss", "bow")
STATS_QUESTION = re.compile(r"(?:damage|sat thuong|scaling|stats?|thong so|attack power|chi so)")
ITEM_KEYS = ("chunk_id", "table_name", "entity_id", "section", "text", "source_url")
MAX_AMBIGUOUS_ENTITIES = 3
MAX_VARIANT_PICKS = 4
RRF_K = 60

type Row = Mapping[str, Any]
type Item = dict[str, Any]
type Mode = Literal["structured", "hybrid", "semantic"]


class Retrieval(TypedDict):
    items: list[Item]
    limit: int
    mode: Mode
    warnings: list[str]


def _result(items: list[Item], limit: int, mode: Mode = "structured", *warnings: str) -> Retrieval:
    return {"items": items, "limit": limit, "mode": mode, "warnings": list(warnings)}


def correct_typo_name(connection: Connection | None, query: str, parsed: SearchQuery,
                      table_name: str | None) -> SearchQuery:
    """Sửa tên gõ sai trong câu hỏi biến thể khi chưa nhận ra thực thể thật nào.

    'Claymor Heavy +10' chỉ khớp được tên 'Heavy' (một infusion); khớp mờ cho ra 'Claymore'.
    Đặt tên đúng lên đầu câu để parse_query đọc lại cấp/infusion người dùng đã viết.
    Chỉ áp dụng khi câu có cấp +N, từ infusion hoặc hỏi chỉ số ('Claymor sát thương bao nhiêu?'):
    chỉ số nằm ở dòng nâng cấp mà vector không tìm. Câu thường đã có vector chịu lỗi chính tả,
    khớp mờ ở đó dễ kéo nhầm tên (ví dụ 'soul of Oceiros' -> 'Soul of Consumed Oceiros').
    """
    if connection is None or any(normalize(name) not in INFUSION_NAMES for name in parsed.names):
        return parsed
    if parsed.level is None and not parsed.names and not STATS_QUESTION.search(intent_text(query)):
        return parsed
    similar = find_similar_name(connection, query, table_name)
    return parse_query(similar + " " + query, [similar]) if similar else parsed


def drop_infusion_word(connection: Connection | None, parsed: SearchQuery) -> SearchQuery:
    """Bỏ infusion khi đối tượng được hỏi không có biến thể nâng cấp nào.

    'Dark' trong 'Karla dark sorceries' là từ thường: Karla là NPC, không có bản Dark.
    Câu có cấp (+N) giữ nguyên, để quy tắc "không thay biến thể" vẫn áp dụng cho vũ khí.
    """
    if parsed.infusion is None or parsed.level is not None or not parsed.names or parsed.warnings:
        return parsed
    if get_upgrade_variants(connection, parsed.names):
        return parsed
    return replace(parsed, infusion=None)


def interleave(groups: Iterable[Sequence[Row]], limit: int) -> list[Row]:
    # Lấy lần lượt từ mỗi nhóm để không nhóm nào chiếm hết bằng chứng; bỏ trùng chunk_id.
    seen: set[str] = set()
    items: list[Row] = []
    for group in zip_longest(*groups):
        for item in group:
            if item is not None and item["chunk_id"] not in seen:
                seen.add(item["chunk_id"])
                items.append(item)
    return items[:limit]


def pick_variants(variants: Iterable[Row], level: str | None, infusion: str | None) -> list[tuple[str, str]]:
    """Chọn biến thể thật để trả lời khi câu hỏi thiếu cấp hoặc infusion, thay vì hỏi lại.

    Thiếu infusion: dùng nhánh chuẩn (Physical/Default/...), không có thì tối đa 3 infusion.
    Thiếu cấp: dùng cấp thấp nhất và cao nhất của từng infusion đã chọn.
    """
    rows = [row for row in variants if (level is None or row["level"] == level)
            and (infusion is None or row["infusion"].lower() == infusion.lower())]
    infusions = sorted({row["infusion"] for row in rows})
    if infusion is None:
        infusions = [name for name in infusions if name.lower() in STANDARD_PATHS][:1] or infusions[:3]
    picked: list[tuple[str, str]] = []
    for name in infusions:
        levels = sorted({row["level"] for row in rows if row["infusion"] == name}, key=int)
        picked += [(value, name) for value in dict.fromkeys([level] if level else [levels[0], levels[-1]])]
    return picked[:MAX_VARIANT_PICKS]


def format_item(row: Row, score: float | None = None, match_type: str = "structured") -> Item:
    metadata = row["metadata"]
    return {**{key: row[key] for key in ITEM_KEYS}, "entity_name": metadata.get("entity_name", ""),
            "score": score, "match_type": match_type, "level": metadata.get("level", ""),
            "infusion": metadata.get("infusion", ""), "facts": row.get("facts")}


def semantic_items(connection: Connection | None, client: QdrantClient, query: str, limit: int,
                   table_name: str | None) -> list[Item]:
    ensure_collection(client)
    vector = encode([query], query=True)[0]
    # ~22.000 dòng nâng cấp (+0…+15, mỗi infusion) gần như trùng chữ, nên chiếm hết top vector
    # rồi bị bỏ sau đó. Câu hỏi biến thể đã đi nhánh SQL, nên vector không cần các bảng này.
    excluded = () if table_name in UPGRADE_TABLES else UPGRADE_TABLES
    hits = search_vectors(client, vector, limit, table_name, excluded)
    rows = get_chunks_by_ids(connection, [hit.payload["chunk_id"] for hit in hits])
    # Bỏ vector cũ nếu văn bản PostgreSQL đã thay đổi hoặc bị xóa.
    return [format_item(row, hit.score, "semantic") for hit in hits
            if (row := rows.get(hit.payload["chunk_id"])) is not None
            and content_hash(row["text"]) == hit.payload.get("content_hash")]


def merge_results(structured: Sequence[Item], semantic: Sequence[Item], limit: int) -> list[Item]:
    # RRF kết hợp thứ hạng, không cộng điểm cosine với điểm SQL khác thang đo.
    items: dict[str, Item] = {}
    ranks: dict[str, float] = {}
    for candidates in (structured, semantic):
        for position, item in enumerate(candidates, 1):
            identifier = item["chunk_id"]
            ranks[identifier] = ranks.get(identifier, 0) + 1 / (RRF_K + position)
            if identifier in items:
                items[identifier]["score"] = item["score"]
                items[identifier]["match_type"] = "both"
            else:
                items[identifier] = item
    ordered = sorted(items, key=lambda identifier: (-ranks[identifier], identifier))[:limit]
    return [{**items[identifier], "retrieval_score": ranks[identifier]} for identifier in ordered]


def transposition_evidence(connection: Connection, reward: str, limit: int) -> list[Row]:
    recipes = find_named_chunks(connection, [reward], ("facts",), 1, "soul_transposition")
    if not recipes:
        return []
    soul = (recipes[0].get("facts") or {}).get("boss_soul", "")
    bosses = find_bosses_dropping(connection, soul)
    if not bosses:
        return []
    drops = find_named_chunks(connection, bosses, LOCATION_SECTIONS, 2, "bosses")
    rewards = find_named_chunks(connection, [reward], ("availability", "description"), limit)
    return interleave([recipes, drops, rewards], limit)


def retrieve(connection: Connection | None, client: QdrantClient, query: str, limit: int = 5,
             table_name: str | None = None, *, semantic_only: bool = False) -> Retrieval:
    if semantic_only:
        return _result(semantic_items(connection, client, query, limit, table_name), limit, "semantic")
    service = is_service_query(query)
    names = find_query_names(connection, query, table_name) if connection is not None else []
    parsed = parse_query(query, names)
    candidates = []
    if connection is not None and (not parsed.names or service):
        candidates = find_alias_candidates(connection, alias_tokens(query), table_name)
        matches = resolve_entities(query, candidates)
        if len(matches) > 1:
            # Không hỏi lại: lấy bằng chứng cho tối đa 3 đối tượng trùng tên, NPC trước.
            chosen = list({match.name: match for match in sorted(
                matches, key=lambda match: match.table_name != "npcs")}.values())[:MAX_AMBIGUOUS_ENTITIES]
            groups = [find_named_chunks(connection, [match.name], section_priority(query), limit, match.table_name)
                      for match in chosen]
            warnings = ()
            if len({match.alias for match in chosen}) < len(chosen):
                warnings = ("Ambiguous name; evidence covers: " + "; ".join(match.name for match in chosen),)
            return _result([format_item(row) for row in interleave(groups, limit)], limit, "structured", *warnings)
        if matches:
            match = matches[0]
            parsed = parse_query(expand_query(query, match), [match.name])
            if match.table_name != "npcs" or service:
                table_name = match.table_name
    parsed = correct_typo_name(connection, query, parsed, table_name)
    parsed = drop_infusion_word(connection, parsed)
    strict = parsed.level is not None or parsed.infusion is not None
    if parsed.warnings:
        return _result([], limit, "structured", *parsed.warnings)
    if strict and not parsed.names:
        return _result([], limit, "structured", "Entity name not found; include its name as stored in the dataset")
    if not strict and table_name is None and len(parsed.names) == 1 and connection is not None:
        intent = intent_text(query)
        if re.search(r"\bboss(?:es)?\b", intent) and re.search(r"\b(?:souls?|linh hon)\b", intent):
            evidence = transposition_evidence(connection, parsed.names[0], limit)
            if evidence:
                return _result([format_item(row) for row in evidence], limit)
    topic = learning_topic(query) if not parsed.names and table_name in (None, "npcs") else None
    vector_query, phrase = query, None
    if topic and connection is not None:
        structured = find_teaching_chunks(connection, topic, limit)
        table_name = "npcs"
        vector_query += "\n" + topic.name + " teacher trainer learn"
    elif parsed.names:
        fully_specified = bool(parsed.level and parsed.infusion)
        picks = []
        if (strict or STATS_QUESTION.search(intent_text(query))) and not fully_specified:
            picks = pick_variants(get_upgrade_variants(connection, parsed.names), parsed.level, parsed.infusion)
            strict = strict or bool(picks)
        if picks:
            structured = interleave([find_named_chunks(connection, parsed.names, section_priority(query, *pick), limit,
                                                       table_name, *pick) for pick in picks], limit)
        elif strict and not fully_specified:
            structured = []  # Không có biến thể khớp điều kiện đã nêu; không thay bằng biến thể khác.
        else:
            sections = section_priority(query, parsed.level, parsed.infusion)
            structured = find_named_chunks(connection, parsed.names, sections, limit, table_name,
                                           parsed.level, parsed.infusion)
    else:
        # Tên không có bản ghi riêng vẫn có thể được nhắc trong chunk của thực thể khác (C26).
        phrase = name_phrase(query, candidates)
        structured = find_phrase_chunks(connection, *phrase, limit, table_name) if phrase else []
    if strict:
        warnings = () if structured else ("No exact variant found; no other level/infusion substituted",)
        if structured and len(parsed.names) > 1:
            present = {row["metadata"]["entity_name"] for row in structured}
            if missing := sorted(set(parsed.names) - present):
                warnings = ("No matching variant in results for: " + ", ".join(missing),)
        return _result([format_item(row) for row in structured], limit, "structured", *warnings)

    semantic = semantic_items(connection, client, vector_query, max(limit * 3, 15), table_name)
    if phrase:
        # Chunk của tên dài hơn (Coiled Sword Fragment) chỉ được giữ khi nhắc đúng cụm, đã có ở structured.
        longer = {candidate["name"] for candidate in candidates
                  if normalize(candidate["name"]).startswith(phrase[0] + " ")}
        semantic = [item for item in semantic if item["entity_name"] not in longer]
    if structured:
        semantic = [item for item in semantic if not item["level"]]
        if service and table_name == "npcs" and parsed.names:
            semantic = [item for item in semantic if item["entity_name"] in parsed.names]
        if topic:
            teacher_names = {row["metadata"].get("entity_name", "") for row in structured}
            semantic = [item for item in semantic if item["entity_name"] in teacher_names]
    items = merge_results([format_item(row) for row in structured], semantic, limit)
    return _result(items, limit, "hybrid" if structured else "semantic")
