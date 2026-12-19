"""Complement hybrid hits with citable passages without increasing the result limit."""
from collections import Counter
from typing import Any

from app.text import contains_name, normalize

type Item = dict[str, Any]

# These sections describe the entity itself. Keep the priorities independent of query language.
SECTIONS = ("starting_equipment", "effect", "in_game_description", "joining", "effects",
            "general_information", "availability", "requirements", "facts", "location", "item_drops")


def context_names(query: str, matches: list[str], hits: list[Item]) -> list[str]:
    """Prefer complete titles over embedded titles, e.g. Knight in Black Knight Sword."""
    text = normalize(query)
    names: list[str] = []
    for name in sorted(matches, key=len, reverse=True):
        title = normalize(name)
        if contains_name(text, title) and not any(contains_name(normalize(other), title) for other in names):
            names.append(name)
            if len(names) == 2:
                break
    if not names:
        recipes = list(dict.fromkeys(h["entity_name"] for h in hits if h["table_name"] == "soul_transposition"))
        if len(recipes) == 2:
            return recipes
    # Short notes often refer to mechanics explained on the same page.
    first = hits[0]
    if len(names) < 2 and first["section"] == "notes" and first["entity_name"] not in names:
        names.insert(0, first["entity_name"])
    return names


def _priority(item: Item, shared_souls: set[str]) -> int:
    table, section = item["table_name"], item["section"]
    if table == "soul_transposition":
        soul = (item.get("facts") or {}).get("boss_soul")
        return -3 if soul in shared_souls else len(SECTIONS)
    if table in ("weapons", "shields") and section == "facts":
        return -2
    if table == "bosses" and section == "item_drops":
        return -1
    return SECTIONS.index(section)


def complement(hits: list[Item], names: list[str], excerpts: list[Item]) -> list[Item]:
    """Keep the first two hits and replace up to two lower-ranked repeats before distinct results."""
    souls = Counter((row.get("facts") or {}).get("boss_soul") for row in excerpts
                    if row["table_name"] == "soul_transposition")
    shared = {soul for soul, count in souls.items() if soul and count > 1}
    ordered = sorted(excerpts, key=lambda row: _priority(row, shared))
    groups = [[row for row in ordered if row["entity_name"] == name] for name in names]
    choices = [group[i] for i in range(2) for group in groups if i < len(group)]

    def replace_cost(index: int) -> tuple[bool, bool, bool, int]:
        item = hits[index]
        earlier = [h for h in hits[:index] if h["entity_name"] == item["entity_name"]]
        repeated = any(h["section"] == item["section"] for h in earlier)
        overview = item["entity_name"] in names and item["section"] in SECTIONS
        return not repeated, overview, not earlier, -index

    # Quest steps may share a section while describing entirely different actions.
    protected = {"steps", "usage", "availability", "notes"}
    slots = sorted((i for i in range(2, len(hits)) if hits[i]["section"] not in protected), key=replace_cost)
    # Displace at most one distinct entity, except to show both sides of a shared recipe.
    distinct_budget = 2 if shared else 1
    result = hits.copy()
    for row in choices[:2]:
        if not slots or any(all(hit[key] == row[key] for key in ("entity_name", "table_name", "section"))
                            for hit in result):
            continue
        index = slots.pop(0)
        distinct, overview, new_name, _ = replace_cost(index)
        if distinct and overview:
            continue
        if distinct and new_name:
            if not distinct_budget or (index < len(hits) - 1 and not shared and hits[0]["section"] != "notes"):
                continue
            distinct_budget -= 1
        result[index] = row
    return result
