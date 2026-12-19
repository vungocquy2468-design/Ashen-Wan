import pytest

from app.rag.search_query import parse_query


@pytest.mark.parametrize("query", [
    "Lothric Knight Sword Heavy +10 có sát thương bao nhiêu?",
    "Physical damage of lothric knight sword +10 heavy?",
])
def test_recognizes_name_and_exact_upgrade(query):
    result = parse_query(query, ["Heavy", "Physical", "Knight", "Lothric Knight Sword"])
    assert result.names == ("Lothric Knight Sword",)
    assert result.level == "+10"
    assert result.infusion == "Heavy"
    assert not result.warnings


def test_infusion_word_inside_entity_name_is_not_a_filter():
    result = parse_query("Who is the Fire Keeper?", ["Fire Keeper"])
    assert result.names == ("Fire Keeper",)
    assert result.infusion is None


def test_ring_variant_in_name_is_not_weapon_upgrade():
    result = parse_query("Wolf Ring +3", ["Wolf Ring", "Wolf Ring +3"])
    assert result.names == ("Wolf Ring +3",)
    assert result.level is None


def test_names_require_word_boundaries():
    assert parse_query("Longsword", ["Sword"]).names == ()


@pytest.mark.parametrize("query", [
    "Lothric Knight Sword Heavy +9 và +10",
    "Lothric Knight Sword Heavy Sharp +10",
    "Claymore và Longsword Heavy +10",
    "Claymore Heavy +9 và Longsword Heavy +10",
    "Claymore Sharp +10 và Longsword Heavy +10",
    "Claymore +10 và Longsword Heavy +10",
])
def test_ambiguous_constraints_are_not_silently_guessed(query):
    assert parse_query(query, ["Lothric Knight Sword", "Claymore", "Longsword"]).warnings


def test_unsupported_level_is_preserved_for_exact_lookup():
    assert parse_query("Claymore Heavy +100", ["Claymore"]).level == "+100"


def test_each_target_has_the_same_explicit_constraints():
    result = parse_query("Claymore Heavy +10 vs Longsword Heavy +10", ["Claymore", "Longsword"])
    assert set(result.names) == {"Claymore", "Longsword"}
    assert (result.infusion, result.level, result.warnings) == ("Heavy", "+10", ())
