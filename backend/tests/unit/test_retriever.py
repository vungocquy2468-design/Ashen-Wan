from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.rag import retriever
from app.storage.qdrant.vector_store import content_hash


def row(identifier="a", level="+10", infusion="Heavy"):
    return dict(chunk_id=identifier, table_name="weapons_upgrades", entity_id="sword",
                section="upgrade", text="physical_damage: 190", source_url="https://example.com/sword",
                metadata={"entity_name": "Lothric Knight Sword", "level": level, "infusion": infusion},
                facts={"physical_damage": "190", "level": level, "infusion": infusion})


@pytest.fixture
def lookup(monkeypatch):
    monkeypatch.setattr(retriever, "find_query_names", lambda *args: ["Lothric Knight Sword"])
    return monkeypatch


def test_exact_upgrade_does_not_need_model_or_qdrant(lookup):
    lookup.setattr(retriever, "find_named_chunks", lambda *args, **kwargs: [row()])
    encode = Mock(side_effect=AssertionError("Should not embed exact lookup"))
    lookup.setattr(retriever, "encode", encode)
    result = retriever.retrieve(Mock(), None, "Lothric Knight Sword Heavy +10")
    assert result["mode"] == "structured"
    assert result["items"][0]["facts"]["physical_damage"] == "190"
    assert result["items"][0]["score"] is None
    assert result["items"][0]["level"] == "+10"
    encode.assert_not_called()


def test_missing_upgrade_does_not_fall_back_to_other_variants(lookup):
    lookup.setattr(retriever, "find_named_chunks", lambda *args, **kwargs: [])
    result = retriever.retrieve(Mock(), None, "Lothric Knight Sword Heavy +99")
    assert result["items"] == []
    assert result["warnings"]


def test_ambiguous_comparison_returns_warning_before_lookup(lookup):
    lookup.setattr(retriever, "find_named_chunks", Mock(side_effect=AssertionError("Ambiguous")))
    result = retriever.retrieve(Mock(), None, "Lothric Knight Sword Heavy +9 và +10")
    assert result["items"] == []
    assert result["warnings"]


def test_name_without_entity_uses_mentions_and_drops_longer_name_vectors(monkeypatch):
    # C26: không có thực thể Coiled Sword; chunk Fragment không nhắc cụm này không được chiếm bằng chứng.
    def chunk(identifier, name, text):
        return dict(chunk_id=identifier, table_name="items", entity_id=identifier, section="lore", text=text,
                    source_url="https://example.com", metadata={"entity_name": name})

    mention = chunk("gundyr", "Iudex Gundyr", "pull the Coiled Sword from his chest")
    fragment = chunk("fragment", "Coiled Sword Fragment", "Returns caster to the last bonfire")
    other = chunk("ash", "Cemetery of Ash", "Description of the Coiled Sword")
    monkeypatch.setattr(retriever, "find_query_names", lambda *args: [])
    monkeypatch.setattr(retriever, "find_alias_candidates", lambda *args: [
        {"name": "Coiled Sword Fragment", "table_name": "items"}])
    phrase = Mock(return_value=[mention])
    monkeypatch.setattr(retriever, "find_phrase_chunks", phrase)
    monkeypatch.setattr(retriever, "semantic_items", lambda *args: [
        retriever.format_item(row, .9, "semantic") for row in (fragment, other)])
    result = retriever.retrieve(Mock(), None, "Coiled Sword dùng ở đâu?")
    assert phrase.call_args.args[1:3] == ("coiled sword", ("fragment",))
    assert sorted(item["entity_name"] for item in result["items"]) == ["Cemetery of Ash", "Iudex Gundyr"]
    assert result["mode"] == "hybrid"


def test_hybrid_deduplicates_and_rejects_stale_vector(lookup):
    current = row(level="", infusion="")
    lookup.setattr(retriever, "find_named_chunks", lambda *args, **kwargs: [current])
    lookup.setattr(retriever, "ensure_collection", lambda *args: None)
    lookup.setattr(retriever, "encode", lambda *args, **kwargs: [[1, 0, 0]])
    lookup.setattr(retriever, "search_vectors", lambda *args: [
        SimpleNamespace(payload={"chunk_id": "a", "content_hash": content_hash(current["text"])}, score=.7),
        SimpleNamespace(payload={"chunk_id": "old", "content_hash": "stale"}, score=.99),
    ])
    lookup.setattr(retriever, "get_chunks_by_ids", lambda *args: {"a": current, "old": row("old")})
    result = retriever.retrieve(Mock(), None, "Lothric Knight Sword lore")
    assert [item["chunk_id"] for item in result["items"]] == ["a"]
    assert result["items"][0]["score"] == .7
    assert result["items"][0]["match_type"] == "both"


def variants(*pairs):
    return [{"level": level, "infusion": infusion} for level, infusion in pairs]


@pytest.mark.parametrize("level,infusion,expected", [
    (None, "Heavy", [("+0", "Heavy"), ("+10", "Heavy")]),           # thiếu cấp: thấp nhất và cao nhất
    ("+10", None, [("+10", "Physical")]),                           # thiếu infusion: nhánh chuẩn
    (None, None, [("+0", "Physical"), ("+10", "Physical")]),
    ("+99", "Heavy", []),                                           # không có thì không thay bằng biến thể khác
])
def test_pick_variants_answers_instead_of_asking(level, infusion, expected):
    rows = variants(("+0", "Heavy"), ("+5", "Heavy"), ("+10", "Heavy"), ("+0", "Physical"), ("+10", "Physical"))
    assert retriever.pick_variants(rows, level, infusion) == expected


def test_pick_variants_without_standard_path_lists_a_few_infusions():
    rows = variants(*[("+10", name) for name in ("Sharp", "Heavy", "Raw", "Chaos")])
    assert retriever.pick_variants(rows, "+10", None) == [("+10", "Chaos"), ("+10", "Heavy"), ("+10", "Raw")]
