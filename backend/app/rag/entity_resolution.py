from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import re

from app.rag.search_query import contains_name, intent_text, normalize, term_pattern

GENERIC_WORDS = frozenset("""armor armour blacksmith boss covenant damage does fingers fire from give given have
help helps item items keeper knight lord mother name names player players prince rebirth
ring service services shield soul souls stats sword that the this weapon weapons
what when where which with younger
""".split())

# Từ xưng hô đứng ngay trước tên ("bà Rosaria", "ông Andre") chỉ người, tức NPC.
HONORIFIC = r"(?<!\w)(?:bà|ông|cô|chị|anh|ngài|nàng|lão|cậu)\s+"
NAME_STOP_WORDS = frozenset("of the a an and or".split())
ALIAS_WORD = re.compile(r"[^\W\d_][\w'-]*")
SERVICE_QUESTION = re.compile(
    r"\b(?:giup|dich vu|vai tro|phan bo|doi chi so|tay (?:diem|chi so)|lam (?:duoc|nhung|gi)|respec|services?|helps?|functions?|"
    r"hoc|day|learn\w*|teach\w*|trainers?|teachers?|"
    r"reallocat\w*|redistribut\w*)\b|\bwhat (?:can|does)\b.*\bdo\b")
# Người dùng nêu loại đối tượng ("nhẫn Wolf", "Lothric shield") thì ưu tiên bảng đó.
TABLE_KEYWORDS = {
    "shields": re.compile(r"\b(?:shield|shields|khien)\b"),
    "rings": re.compile(r"\b(?:ring|rings|nhan)\b"),
    "weapons": re.compile(r"\b(?:weapons?|vu khi)\b"),
    "covenants": re.compile(r"\b(?:covenants?|giao uoc)\b"),
}
MIN_ALIAS_LENGTH = 4
MAX_ALIAS_TOKENS = 16

type Candidate = Mapping[str, str]


@dataclass(frozen=True, slots=True)
class EntityMatch:
    name: str
    table_name: str
    alias: str


def alias_tokens(value: str) -> tuple[str, ...]:
    words = (word.removesuffix("'s") for word in ALIAS_WORD.findall(normalize(value)))
    return tuple(dict.fromkeys(
        word for word in words if len(word) >= MIN_ALIAS_LENGTH and word not in GENERIC_WORDS))[:MAX_ALIAS_TOKENS]


def is_service_query(query: str) -> bool:
    return SERVICE_QUESTION.search(intent_text(query)) is not None


def _aliases(name: str) -> set[str]:
    return {alias for alias in (name, name.split(",", 1)[0], name.split(" of ", 1)[0], *alias_tokens(name))
            if len(alias) >= MIN_ALIAS_LENGTH and alias not in GENERIC_WORDS}


def _drop_contained_names(matches: list[EntityMatch]) -> list[EntityMatch]:
    names = {match.name: normalize(match.name) for match in matches}
    return [match for match in matches if not any(
        names[match.name] in names[other.name] and len(other.name) > len(match.name) for other in matches)]


def resolve_entities(query: str, candidates: Sequence[Candidate]) -> list[EntityMatch]:
    text = normalize(query)
    matches: dict[tuple[str, str], EntityMatch] = {}
    for candidate in candidates:
        found = [alias for alias in _aliases(normalize(candidate["name"])) if contains_name(text, alias)]
        if found:
            match = EntityMatch(candidate["name"], candidate["table_name"], max(found, key=len))
            matches[(match.table_name, match.name)] = match
    result = list(matches.values())
    exact = [match for match in result if contains_name(text, normalize(match.name))]
    if exact:
        result = _drop_contained_names(exact)
        if is_service_query(query) and any(match.table_name == "npcs" for match in result):
            # Tên đầy đủ của một NPC không che tên gọi tắt của NPC khác.
            remaining = text
            for match in result:
                remaining = re.sub(term_pattern(normalize(match.name)), " ", remaining)
            result.extend(match for match in matches.values() if match.table_name == "npcs"
                          and match not in exact and contains_name(remaining, match.alias))
    else:
        anchors = [match.alias for match in result if match.table_name == "npcs"]
        if not anchors:
            return []
        # Chỉ các đối tượng cùng tên gọi NPC mới là lựa chọn mơ hồ của tên đó.
        result = [match for match in result if any(contains_name(normalize(match.name), alias) for alias in anchors)]
    npc_names = {match.name for match in result if match.table_name == "npcs"}
    result = [match for match in result if not (match.name in npc_names and match.table_name in ("enemies", "quests"))]
    intent = intent_text(query)
    preferred = [match for match in result
                 if match.table_name in TABLE_KEYWORDS and TABLE_KEYWORDS[match.table_name].search(intent)]
    honored = [match for match in result if match.table_name == "npcs"
               and re.search(HONORIFIC + re.escape(match.alias) + r"(?!\w)", text)]
    if preferred:
        result = preferred
    elif honored:
        result = honored
    elif any(match.table_name == "npcs" for match in result) and is_service_query(query):
        result = [match for match in result if match.table_name == "npcs"]
    return sorted(result, key=lambda match: (match.table_name, match.name))


def name_phrase(query: str, candidates: Sequence[Candidate]) -> tuple[str, tuple[str, ...]] | None:
    # Tên trong câu là phần đầu của tên thực thể dài hơn nhưng không phải thực thể riêng
    # (Coiled Sword so với Coiled Sword Fragment): trả cụm đó và các từ tiếp theo cần loại.
    text = normalize(query)
    best: str | None = None
    following: set[str] = set()
    for candidate in candidates:
        words = normalize(candidate["name"]).split()
        if contains_name(text, " ".join(words)):
            return None
        for size in range(len(words) - 1, 1, -1):
            phrase = " ".join(words[:size])
            if words[size - 1] in NAME_STOP_WORDS or not contains_name(text, phrase):
                continue
            if best is None or len(phrase) > len(best):
                best, following = phrase, set()
            if phrase == best:
                following.add(words[size])
            break
    return (best, tuple(sorted(following))) if best else None


def expand_query(query: str, match: EntityMatch) -> str:
    return re.sub(term_pattern(match.alias), lambda _: match.name, normalize(query))
