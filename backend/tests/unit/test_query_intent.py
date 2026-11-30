import pytest

from app.rag.query_intent import (GENERAL_SECTIONS, LORE_SECTIONS, SERVICE_SECTIONS, STATS_SECTIONS,
                                  learning_topic, section_priority)


@pytest.mark.parametrize("query", ["tôi muốn học phép thuật hỏa thì học ở ai", "Học hỏa thuật ở ai?",
                                   "ai dạy phép lửa", "Who teaches pyromancy?", "where can I learn pyromancies?"])
def test_recognizes_pyromancy_learning_intent(query):
    assert learning_topic(query).name == "pyromancy"


@pytest.mark.parametrize("query,expected", [("Who teaches sorceries?", "sorcery"),
                                          ("Ai dạy phép màu?", "miracles")])
def test_supports_other_spell_schools(query, expected):
    assert learning_topic(query).name == expected


@pytest.mark.parametrize("query", ["Lothric Knight Sword Fire +10 damage", "Pyromancy lore",
                                   "Tôi muốn học phép thuật", "learn sorcery and pyromancy"])
def test_does_not_guess_without_one_clear_learning_topic(query):
    assert learning_topic(query) is None


@pytest.mark.parametrize("query,level,expected", [
    ("Blacksmith Andre giúp được gì?", None, SERVICE_SECTIONS),
    ("Claymore lore", None, LORE_SECTIONS),
    ("Fire Keeper cốt truyện", None, LORE_SECTIONS),
    ("Claymore sát thương", None, STATS_SECTIONS),
    ("Claymore", "+10", STATS_SECTIONS),
    ("Andre giúp gì cho Claymore +10", "+10", STATS_SECTIONS),  # Có cấp thì chỉ số trước, kể cả câu dịch vụ.
    ("Wolf Ring", None, GENERAL_SECTIONS),
])
def test_section_priority_follows_question_intent(query, level, expected):
    assert section_priority(query, level) == expected
