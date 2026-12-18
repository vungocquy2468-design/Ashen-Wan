"""Small fielded index over public VS2 passages, independent of the question suites."""
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from math import log
from string import punctuation
from threading import Lock
from weakref import WeakKeyDictionary

from sqlalchemy.engine import Connection

from app.rag.agent.descriptions import CLUES, DescriptionIndex, concepts, has_clues
from app.rag.agent.vocabulary import ALIASES, HEADINGS, TERMS
from app.storage.postgres.repositories import get_chunks_by_ids, search_documents
from app.storage.qdrant.vector_store import content_hash
from app.text import normalize

_SEPARATORS = str.maketrans({ch: " " for ch in punctuation + "“”–…"})
_SKIP = set("the and with for from are can what does have that when this how you which has was not who".split())


def words(text: str) -> list[str]:
    return normalize(text).translate(_SEPARATORS).split()


def _expand(tokens: list[str], glossary: dict[str, str]) -> list[str]:
    result = []
    start = 0
    while start < len(tokens):
        for size in range(min(5, len(tokens) - start), 0, -1):
            if value := glossary.get(" ".join(tokens[start:start + size])):
                result.append(value)
                start += size
                break
        else:
            start += 1
    return result


@dataclass(frozen=True)
class Document:
    key: str
    table: str
    name: str
    section: str
    digest: str
    title: frozenset[str]
    base_stats: bool
    recipe: str


class PassageIndex:
    def __init__(self, rows: Iterable[tuple[str, str, str, str, str]]) -> None:
        self.docs: list[Document] = []
        self.descriptions = DescriptionIndex()
        self.by_name: dict[tuple[str, str, str], list[Document]] = defaultdict(list)
        self.postings: dict[str, list[int]] = defaultdict(list)
        for key, table, name, section, text in rows:
            title = frozenset(words(name)) - _SKIP
            if any(word.endswith("ring") and word != "ring" for word in title):
                title = title.union({"ring"})
            base_stats = "ng: 0 |" in text and ("variant: Main |" in text or "variant: Default |" in text)
            recipe = text.partition("boss_soul: ")[2].partition(" ;")[0] if table == "soul_transposition" else ""
            doc = Document(key, table, name, section.split(" > ")[0], content_hash(text), title, base_stats, recipe)
            body = text.partition("Content: ")[2] or text
            body_terms = set(words(body)) - _SKIP
            self.descriptions.add(len(self.docs), doc.section, body_terms)
            self.by_name[table, name, doc.section].append(doc)
            for token in title.union(body_terms):
                if len(token) >= 3 and token not in _SKIP:
                    self.postings[token].append(len(self.docs))
            self.docs.append(doc)

    def candidates(self, hints: "Hints", table: str | None, hits: list[dict]) -> list[Document]:
        literal, aliases, expanded, headings = hints.literal, hints.aliases, hints.expanded, hints.headings
        terms = literal | expanded
        scores = Counter()
        for term in sorted(terms):
            posting = self.postings.get(term)
            if not posting:
                continue
            weight = min(6, log(len(self.docs) / len(posting))) * (1 if term in literal else 0.8)
            for idx in posting:
                scores[idx] += weight
        ranked = []
        seen_names = {r["entity_name"] for r in hits}
        for idx, score in scores.items():
            doc = self.docs[idx]
            if table and doc.table != table:
                continue
            matched = doc.title & terms
            coverage = len(matched) / max(1, len(doc.title))
            score += 4 * len(matched) + 6 * coverage
            if doc.base_stats and "stats" in headings:
                score += 7
            if doc.name in aliases:
                score += 11
                if doc.section == "in_game_description":
                    score += 9
            if doc.name in seen_names:
                score += 5 if doc.section in headings else 2
            if doc.section in headings or (doc.section.endswith("_rules") and doc.section[:-6] in matched):
                score += 9
            elif doc.section in ("effect", "general_information", "facts", "availability", "location"):
                score += 2
            if doc.table.endswith("_stats") and "stats" not in headings:
                score -= 6
            if doc.section == "facts" and doc.table == "soul_transposition" and "soul" in expanded:
                score += 14
            if doc.section == "notes" and "notes" in headings:
                score += 3
            if doc.section == "effect" and doc.name in aliases:
                score += 4
            if score >= 10:
                ranked.append((-score, doc.key, doc))
        ranked.sort()
        chosen = []
        for _, _, doc in ranked:
            if any(doc.name == prev.name and doc.section == prev.section for prev in chosen):
                continue
            chosen.append(doc)
            if len(chosen) == 2:
                break
        uniform = len(hits) >= 4 and len({item["section"] for item in hits}) == 1
        fallback = [] if uniform else chosen
        # A transposition recipe has sibling rewards linked by the same boss soul.
        if chosen and chosen[0].recipe and "soul" in expanded:
            related = [doc for doc in self.docs if doc.recipe == chosen[0].recipe and doc.name != chosen[0].name]
            if len(related) == 1:
                return [] if uniform else [chosen[0], related[0]]
        if len(aliases) > 1:
            distinct = {doc.name: doc for _, _, doc in reversed(ranked) if doc.name in aliases}
            if len(distinct) > 1:
                return [] if uniform else list(distinct.values())
        # Preserve a named target in the requested section, even for partial names.
        # A location nickname can qualify a description of a different entity.
        if not hints.clues or any((doc.name in aliases and doc.table != "locations")
                                  or (doc.section in headings and doc.title & literal)
                                  or (doc.title and doc.title <= literal) for doc in chosen):
            return fallback
        ranked_ids = self.descriptions.rank(hints.clues, table, self.docs)
        if not ranked_ids:
            return fallback
        lead = self.docs[ranked_ids[0]]
        # Pair identifying text with supporting evidence from the same entity.
        if "availability" in headings:
            sections = ("availability",)
        else:
            sections = ("usage", "effect") if "unlock" in hints.clues else ("effect", "usage")
        if lead.section not in sections:
            for section in sections:
                if sources := self.by_name.get((lead.table, lead.name, section)):
                    return [lead, min(sources, key=lambda doc: doc.key)]
        return [lead, *[doc for doc in fallback if doc.key != lead.key]][:2]


@dataclass
class Hints:
    literal: set[str]
    aliases: list[str]
    expanded: set[str]
    headings: set[str]
    clues: set[str]


def expand(query: str) -> Hints | None:
    tokens = words(query)
    aliases = _expand(tokens, ALIASES)
    # In combinations STR/DEX/etc. describe a build more often than a named entity.
    if len(aliases) > 1:
        aliases = [n for n in aliases if n not in ("Dexterity", "Strength", "Faith", "Intelligence")]
    translations = _expand(tokens, TERMS)
    headings = set(" ".join(_expand(tokens, HEADINGS)).split())
    literal = set(tokens) - _SKIP
    descriptions = _expand(tokens, CLUES)
    clues = concepts(literal | set(words(" ".join(translations + descriptions))))
    if not (descriptions or has_clues(literal) or clues & {"hp", "fp", "critical"}):
        clues = set()
    if not (translations or aliases or headings or clues):
        return None
    return Hints(literal, aliases, set(words(" ".join(aliases + translations))), headings, clues)


_indexes = WeakKeyDictionary()
_lock = Lock()


def localized_rows(connection: Connection, query: str, table: str | None, hits: list[dict]) -> list[dict]:
    hints = expand(query)
    if not hints:
        return []
    with _lock:
        index = _indexes.get(connection.engine)
        if index is None:
            index = PassageIndex(search_documents(connection))
            _indexes[connection.engine] = index
    candidates = index.candidates(hints, table, hits)
    rows = get_chunks_by_ids(connection, [doc.key for doc in candidates])
    return [row for doc in candidates if (row := rows.get(doc.key)) and row["source_url"]
            and row["table_name"] == doc.table and row["metadata"]["entity_name"] == doc.name
            and content_hash(row["text"]) == doc.digest]


def blend(hits: list[dict], extra: list[dict], limit: int) -> list[dict]:
    def key(item: dict) -> tuple:
        return item["entity_name"], item["section"], item["table_name"], item["chunk_id"] if item["section"] == "stats" else None

    covered = {key(item) for item in extra[:2]}

    def cost(i: int) -> tuple:
        item = hits[i]
        section = item["section"]
        repeat = any(key(h) == key(item) for h in hits[:i])
        useful = section in ("effect", "effects", "in_game_description", "starting_equipment", "availability",
                             "general_information", "item_drops", "joining", "facts", "steps")
        protected = section in ("steps", "walkthrough", "strategies", "progression", "in_game_description")
        if i < 2 and section == "moveset":
            protected = True
        return (not repeat and key(item) in covered, protected, not repeat, useful or section == "notes", i < 2, -i)

    result = hits.copy()
    slots = sorted(range(len(hits)), key=cost)
    for item in extra[:2]:
        if any(key(item) == key(r) for r in result):
            continue
        if len(result) < limit:
            result.append(item)
        elif slots and not cost(slots[0])[0]:
            result[slots.pop(0)] = item
    return result
