from collections import Counter
import json
from pathlib import Path
from unittest.mock import Mock

from app.rag.agent import localized
from app.rag.agent.localized import PassageIndex, blend, expand, localized_rows
from scripts.player_cases import validate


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
