from collections import Counter
import json
from pathlib import Path
from unittest.mock import Mock

from app.rag.agent import localized
from app.rag.agent.localized import PassageIndex, blend, expand, localized_rows
from scripts.player_cases import validate


def test_pilot_distribution_and_disjoint_questions():
    root = Path(__file__).parents[1] / "fixtures"
    cases = json.loads((root / "pilot_cases.json").read_text(encoding="utf-8"))
    validate(cases)
    assert [case["id"] for case in cases] == [f"F{i:03}" for i in range(1, 51)]
    assert Counter(c["group"] for c in cases) == {
        "ordinary": 10, "description": 10, "nickname": 5, "comparison": 10, "quest_strategy": 10, "boundary": 5}
    assert Counter(c["expect"] for c in cases) == {"answer": 45, "clarify": 3, "insufficient": 2}
    for path in root.glob("*cases.json"):
        if path.name != "pilot_cases.json":
            other = json.loads(path.read_text(encoding="utf-8"))
            assert not {c["query"].casefold() for c in cases} & {c["query"].casefold() for c in other}


def test_description_index_distinguishes_resource_trigger_and_category_without_names():
    index = PassageIndex([
        ("a", "rings", "Slate", "effect", "Restores FP on critical attacks."),
        ("b", "rings", "Stone", "effect", "Recover HP on a kill."),
        ("c", "rings", "Quartz", "effect", "Recovers HP on critical attacks."),
        ("d", "spells", "Amber", "effect", "Regain health on a backstab."),
    ])
    for query, table, expected in [
        ("nhẫn hồi máu khi chí mạng", "rings", "c"), ("restore FP on backstab", "rings", "a"),
        ("recover health after killing", "rings", "b"), ("phép hồi máu khi đâm lén", "spells", "d"),
    ]:
        docs = index.candidates(expand(query), table, [])
        assert docs[0].key == expected
        assert all(doc.table == table for doc in docs)


def test_description_finds_related_sections_for_unseen_entities():
    index = PassageIndex([
        ("a", "shields", "Silver Leaf", "lore", "A shield of wood shaped like a pig."),
        ("b", "shields", "Silver Leaf", "availability", "Behind a wall."),
        ("c", "shields", "Other", "availability", "By a pig."),
    ])
    hits = [{"entity_name": "Other", "section": "availability"}] * 5
    docs = index.candidates(expand("khiên gỗ hình heo nhặt ở đâu"), None, hits)
    assert [doc.key for doc in docs] == ["a", "b"]


def test_descriptive_clues_find_characters_attacks_and_places_in_their_own_sections():
    index = PassageIndex([
        ("a", "npcs", "Traveller", "location", "An imprisoned pilgrim near a broken bridge."),
        ("b", "bosses", "Stranger", "moveset > Phase Two", "A charge followed by a freezing cloud."),
        ("c", "locations", "Hollow", "general_information", "A swamp with a cemetery near the cathedral."),
    ])
    for query, expected in [
        ("NPC hành hương bị nhốt gần cây cầu gãy", "a"),
        ("boss lao tới rồi phun sương băng", "b"),
        ("map đầm lầy có nghĩa địa gần nhà thờ", "c"),
    ]:
        hints = expand(query)
        ranked = index.descriptions.rank(hints.clues, None, index.docs)
        assert index.docs[ranked[0]].key == expected


def test_partial_name_in_requested_section_survives_an_incidental_location_match():
    index = PassageIndex([
        ("route", "locations", "Amber Valley", "walkthrough", "Take the road to the east."),
        ("notes", "locations", "Amber Valley", "general_information", "A road through the woods."),
        ("npc", "npcs", "Guard", "location", "Near the swamp, cathedral, bridge and castle in Amber Valley."),
    ])
    hits = [{"entity_name": "Amber Valley", "section": "walkthrough"}]
    hints = expand("Từ Amber đi thẳng lên lâu đài qua nhà thờ, cầu và đầm lầy thế nào?")
    assert index.descriptions.rank(hints.clues, None, index.docs) == [2]
    assert index.candidates(hints, None, hits)[0].key == "route"


def test_holdout_is_disjoint_from_existing_suites():
    root = Path(__file__).parents[1] / "fixtures"
    cases = json.loads((root / "holdout_cases.json").read_text(encoding="utf-8"))
    validate(cases)
    assert [c["id"] for c in cases] == [f"H{i:03}" for i in range(1, 101)]
    assert Counter(c["group"] for c in cases) == {
        "description": 40, "nickname": 20, "conditions": 15, "advice": 15, "boundary": 10}
    assert Counter(c["expect"] for c in cases) == {"answer": 90, "clarify": 5, "insufficient": 5}
    assert not any(c.get("history") for c in cases)
    for path in root.glob("*cases.json"):
        if path.name != "holdout_cases.json":
            previous = json.loads(path.read_text(encoding="utf-8"))
            assert not {c["query"].casefold() for c in cases} & {c["query"].casefold() for c in previous}


def test_alias_expansion_respects_boundaries_and_longest_phrase():
    assert expand("NHẪN rắn bạc, stack thế nào?").aliases == ["Covetous Silver Serpent Ring"]
    assert expand("unchanged English words") is None
    assert expand("uchiha") is None
    assert expand("FUGS với Uchi").aliases == ["Fume Ultra Greatsword", "Uchigatana"]


def test_related_rewards_share_a_soul_and_respect_table_filters():
    docs = [("a", "soul_transposition", "Ember Axe", "facts", "boss_soul: X ; cost_souls: 0"),
            ("b", "soul_transposition", "Test Sword", "facts", "boss_soul: X ; cost_souls: 0"),
            ("c", "soul_transposition", "Other", "facts", "boss_soul: Y ; cost_souls: 1")]
    index = PassageIndex(docs)
    query = expand("Ember Axe đổi bằng linh hồn nào?")
    assert [doc.key for doc in index.candidates(query, None, [])] == ["a", "b"]
    assert index.candidates(query, "weapons", []) == []


def test_cached_candidates_recheck_current_postgres_text_and_source(monkeypatch):
    connection = Mock()
    body = "Content: restores stamina"
    read = Mock(return_value=[("doc", "shields", "Grass Crest Shield", "effect", body)])
    monkeypatch.setattr(localized, "search_documents", read)
    row = {"text": body, "source_url": "url", "table_name": "shields", "metadata": {"entity_name": "Grass Crest Shield"}}
    rows = {"doc": row}
    monkeypatch.setattr(localized, "get_chunks_by_ids", lambda *_: rows)
    assert localized_rows(connection, "khiên cỏ", None, []) == [row]
    for change in ({"source_url": ""}, {"text": "changed"}, {"table_name": "rings"}):
        rows["doc"] = {**row, **change}
        assert not localized_rows(connection, "khiên cỏ", None, [])
    rows.clear()
    assert not localized_rows(connection, "khiên cỏ", None, [])
    read.assert_called_once_with(connection)


def test_blend_keeps_distinct_sources_and_obeys_the_limit():
    def hit(name, section, key):
        return dict(entity_name=name, section=section, table_name="items", chunk_id=key)

    hits = [hit("a", "effect", "1"), hit("b", "notes", "2"), hit("a", "effect", "3"), hit("c", "lore", "4")]
    extra = [hits[0], hit("d", "usage", "5")]
    result = blend(hits, extra, 4)
    assert {i["chunk_id"] for i in result} == {"1", "2", "4", "5"}
    assert blend([], extra, 1) == [hits[0]]
    assert hits[2]["chunk_id"] == "3"
