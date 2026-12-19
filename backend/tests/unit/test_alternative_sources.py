import json
from pathlib import Path

import pytest

from scripts.evaluate_chat import check_case
from scripts.evidence_checks import load_alternatives
from scripts.rescore_chat import rescore


PATH = Path(__file__).parents[1] / "fixtures" / "pilot_cases.json"
CASES = json.loads(PATH.read_text(encoding="utf-8"))
CASE = next(c for c in CASES if c["id"] == "F043")
RULES = load_alternatives(PATH, CASES)["F043"]
RULE = RULES["Abyss Watchers"][0]
SOURCE = {"entity_name": RULE["entity"], "source_url": RULE["url"], "id": 1, "table_name": RULE["table"],
          "text": " ".join(RULE["terms"]), "text_vi": "Gặp Sirris ở Firelink Shrine."}
RESPONSE = {"answer": "Gặp Sirris tại Firelink Shrine [1].", "sources": [SOURCE],
            "needs_clarification": False, "insufficient_evidence": False}


def test_reviewed_source_does_not_change_legacy_score():
    assert check_case(CASE, RESPONSE)
    assert not check_case(CASE, RESPONSE, alternatives=RULES)
    assert check_case(CASE, RESPONSE)


@pytest.mark.parametrize("change", [
    {"answer": "Firelink Shrine [2]"}, {"answer": "Anor Londo [1]"}, {"unverified": True},
    {"sources": [{**SOURCE, "source_url": "https://example.com"}]},
    {"sources": [{**SOURCE, "table_name": "enemies"}]},
    {"sources": [{**SOURCE, "entity_name": "Karla"}]},
    {"sources": [{**SOURCE, "text": "Sirris and Abyss Watchers in Firelink Shrine"}]},
    {"sources": [{**SOURCE, "text": t} for t in RULE["terms"]]},
    {"needs_clarification": True}, {"insufficient_evidence": True},
])
def test_unrelated_or_incomplete_alternative_is_not_enough(change):
    assert check_case(CASE, {**RESPONSE, **change}, alternatives=RULES)


def test_equivalence_preserves_other_requirements():
    for extra in ({"entities": ["Abyss Watchers", "Dancer"], "expect_all_entities": True},
                  {"contains": ["missing"]}, {"expect_stats": True}):
        assert check_case({**CASE, **extra}, RESPONSE, alternatives=RULES)


def test_source_cannot_count_twice_in_a_comparison(tmp_path):
    path = tmp_path / "sample.json"
    path.with_suffix(".alternatives.json").write_text(json.dumps({"F043": RULES}), encoding="utf-8")
    case = {**CASE, "source_terms": {**CASE["source_terms"], RULE["entity"]: ["Firelink Shrine"]}}
    with pytest.raises(ValueError, match="two comparison targets"):
        load_alternatives(path, [case])


def test_replay_matches_questions_and_rejects_duplicate_rows(tmp_path):
    path, rows = tmp_path / "sample.json", tmp_path / "results.ndjson"
    path.write_text(json.dumps([CASE]), encoding="utf-8")
    path.with_suffix(".alternatives.json").write_text(json.dumps({"F043": RULES}), encoding="utf-8")
    item = {"id": CASE["id"], "query": CASE["query"], "response": RESPONSE}
    rows.write_text(json.dumps(item), encoding="utf-8")
    report = rescore(path, rows)
    assert report["pass"] == 0 and report["pass_with_alternatives"] == 1 and report["equivalent_only"] == ["F043"]
    rows.write_text(json.dumps({**item, "query": "different"}), encoding="utf-8")
    with pytest.raises(ValueError, match="differs"):
        rescore(path, rows)
    rows.write_text((json.dumps(item) + "\n") * 2, encoding="utf-8")
    with pytest.raises(ValueError, match="one saved response"):
        rescore(path, rows)
