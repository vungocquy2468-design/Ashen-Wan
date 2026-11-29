from collections.abc import Iterable
from dataclasses import dataclass
import re
import unicodedata


INFUSIONS = ("Blessed", "Blood", "Chaos", "Crystal", "Dark", "Deep", "Fire", "Heavy",
             "Hollow", "Lightning", "Poison", "Raw", "Refined", "Sharp", "Simple")
INFUSION_NAMES = frozenset(name.lower() for name in (*INFUSIONS, "Physical", "Default", "Unique", "Boss", "Bow"))
LEVEL_PATTERN = re.compile(r"(?<!\w)\+\s*(\d+)(?!\d)")
# Không hiểu Fire trong Fire Keeper hoặc 'fire damage' là infusion Fire.
INFUSION_PATTERNS = {name: re.compile(r"\b" + name.lower() + r"\b(?!\s+(?:damage|defense|resistance)\b)")
                     for name in INFUSIONS}
MULTIPLE_TARGETS = "Multiple entities or variants requested; search one entity/variant at a time"


def normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).replace("’", "'").lower().split())


def intent_text(query: str) -> str:
    """Bỏ dấu tiếng Việt để regex ý định khớp cả câu có dấu lẫn không dấu."""
    return "".join(char for char in unicodedata.normalize("NFD", normalize(query))
                   if unicodedata.category(char) != "Mn").replace("đ", "d")


def term_pattern(term: str) -> str:
    return r"(?<!\w)" + re.escape(term) + r"(?!\w)"


def contains_name(text: str, name: str) -> bool:
    return re.search(term_pattern(name), text) is not None


@dataclass(frozen=True, slots=True)
class SearchQuery:
    names: tuple[str, ...]
    level: str | None
    infusion: str | None
    warnings: tuple[str, ...] = ()


def parse_query(query: str, candidates: Iterable[str]) -> SearchQuery:
    text = normalize(query)
    normalized = {name: normalize(name) for name in set(candidates)}
    found = [name for name in sorted(normalized, key=lambda name: (-len(name), name))
             if contains_name(text, normalized[name])]
    names = [name for name in found if not any(
        normalized[name] in normalized[other] for other in found if len(other) > len(name))]
    if any(normalized[name] not in INFUSION_NAMES for name in names):
        names = [name for name in names if normalized[name] not in INFUSION_NAMES]
    remainder = text
    for name in names:
        remainder = re.sub(term_pattern(normalized[name]), " ", remainder)
    levels = {f"+{int(level)}" for level in LEVEL_PATTERN.findall(remainder)}
    infusions = [name for name, pattern in INFUSION_PATTERNS.items() if pattern.search(remainder)] if names else []
    ambiguous = len(levels) > 1 or len(infusions) > 1 or (len(names) > 1 and bool(levels or infusions))
    return SearchQuery(
        names=tuple(names),
        level=next(iter(levels)) if len(levels) == 1 else None,
        infusion=infusions[0] if len(infusions) == 1 else None,
        warnings=(MULTIPLE_TARGETS,) if ambiguous else (),
    )
