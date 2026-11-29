import pytest

from app.rag.query_intent import learning_topic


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
