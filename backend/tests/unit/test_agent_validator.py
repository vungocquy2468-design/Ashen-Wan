import pytest

from app.rag.agent.validator import drop_unsupported, number_values, validate_answer

EVIDENCE = {
    "claymore-heavy-10": {"entity_name": "Claymore", "level": "+10", "infusion": "Heavy",
                          "text": "Claymore. infusion: Heavy; level: +10; physical_damage: 255; weight: 9.0"},
    "great-mace-heavy-10": {"entity_name": "Great Mace", "level": "+10", "infusion": "Heavy",
                            "text": "Great Mace. physical_damage: 320; souls: 10000"},
}
NAMES = ["Claymore", "Great Mace", "Lothric Knight Sword"]


def test_answer_grounded_in_cited_evidence_passes():
    answer = "Claymore Heavy +10 có 255 sát thương vật lý [1], nặng 9 [1]; Great Mace có 320 [2]."
    result = validate_answer(answer, ["claymore-heavy-10", "great-mace-heavy-10"], EVIDENCE, known_names=NAMES)
    assert result.ok, result.problems


def test_citations_must_exist_and_not_be_empty():
    assert validate_answer("Không đủ bằng chứng.", [], EVIDENCE).problems == ("no_citation: cite at least one chunk_id",)
    assert "unknown_citation: made-up" in validate_answer("Claymore", ["made-up"], EVIDENCE).problems


def test_number_must_come_from_cited_chunk_not_just_any_evidence():
    # 320 có trong kho nhưng chỉ ở chunk Great Mace, không phải chunk được trích.
    result = validate_answer("Claymore Heavy +10 có 320 sát thương.", ["claymore-heavy-10"], EVIDENCE)
    assert result.problems == ("number_not_in_evidence: 320",)


def test_numbers_from_the_question_are_allowed():
    result = validate_answer("Claymore +15 không có trong dữ liệu; +10 có 255.", ["claymore-heavy-10"], EVIDENCE,
                             question="Claymore +15 bao nhiêu?")
    assert result.ok, result.problems


def test_entity_name_must_appear_in_cited_evidence():
    result = validate_answer("Claymore mạnh hơn Lothric Knight Sword.", ["claymore-heavy-10"], EVIDENCE,
                             known_names=NAMES)
    assert result.problems == ("name_not_in_evidence: Lothric Knight Sword",)


@pytest.mark.parametrize("token,expected", [
    ("255", {255.0}), ("9,5", {9.5}), ("10.000", {10.0, 10000.0}), ("10,000", {10.0, 10000.0}),
    ("1.2.3", set()),
])
def test_number_values_accept_vietnamese_and_english_separators(token, expected):
    assert number_values(token) == expected


def test_vietnamese_thousands_matches_plain_number_in_evidence():
    assert validate_answer("Great Mace bán 10.000 souls.", ["great-mace-heavy-10"], EVIDENCE).ok


def test_drop_unsupported_removes_only_sentences_without_source():
    answer = ("Claymore Heavy +10 có 255 sát thương vật lý. Nó nặng 320 đơn vị. Lothric Knight Sword yếu hơn.\n"
              "- Claymore nặng 9.0.")
    kept, dropped = drop_unsupported(answer, ["claymore-heavy-10"], EVIDENCE, known_names=NAMES)
    assert kept == "Claymore Heavy +10 có 255 sát thương vật lý.\n- Claymore nặng 9.0."
    assert dropped == 2


def test_drop_unsupported_keeps_grounded_answer_unchanged():
    answer = "Claymore Heavy +10 có 255 sát thương vật lý.\n\nGreat Mace có 320."
    cited = ["claymore-heavy-10", "great-mace-heavy-10"]
    assert drop_unsupported(answer, cited, EVIDENCE, known_names=NAMES) == (answer, 0)
