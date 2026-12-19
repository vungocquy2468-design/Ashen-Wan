from collections import Counter
from contextlib import nullcontext
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from scripts import evaluate, evaluate_chat, player_cases

FIXTURES = Path(__file__).parents[1] / "fixtures"
CASES = json.loads((FIXTURES / "player_cases.json").read_text(encoding="utf-8"))
SWORD = {"id": "T1", "group": "test", "query": "Sword?", "expect": "answer", "entities": ["Sword"],
         "source_terms": {"Sword": ["level: +1", "Sharp"]}, "contains": ["19"]}


def test_suite_coverage_and_unique_questions():
    player_cases.validate(CASES)
    assert [c["id"] for c in CASES] == [f"P{i:03}" for i in range(1, 341)]
    assert len({c["group"] for c in CASES}) == 19
    assert Counter(c["expect"] for c in CASES) == {"answer": 320, "clarify": 10, "insufficient": 10}
    assert sum(bool(c.get("history")) for c in CASES) == 10
    assert sum(len(c.get("entities", [])) > 1 for c in CASES) == 21
    legacy = json.loads((FIXTURES / "chat_cases.json").read_text(encoding="utf-8"))
    assert not {c["query"].casefold() for c in CASES} & {c["query"].casefold() for c in legacy}


@pytest.mark.parametrize("change", [
    {"expect": "clarify"}, {"contains": [""]}, {"source_terms": {"Sword": []}},
    {"entities": ["Sword", "Axe"]}, {"history": [{"question": " "}]},
])
def test_invalid_constraints(change):
    with pytest.raises(ValueError):
        player_cases.validate([{**SWORD, **change}])


def test_rejects_rewording_only_in_capitalization_and_punctuation():
    with pytest.raises(ValueError, match="duplicate"):
        player_cases.validate([SWORD, {**SWORD, "id": "T2", "query": " SWORD ! "}])


def test_csv_requires_one_matching_source_and_correct_value(tmp_path):
    path = tmp_path / "chunks.csv"
    rows = ("entity_name,source_url,text\nSword,,level: +1 Sharp 19\nSword,url,level: +1\n"
            "Sword,url,level: +10 Sharp 19\n")
    path.write_text(rows, encoding="utf-8")
    with pytest.raises(ValueError, match="T1"):
        player_cases.validate([SWORD], path)
    rows += "Sword,url,level: +1 Sharp 190\n"
    path.write_text(rows, encoding="utf-8")
    with pytest.raises(ValueError, match="missing values"):
        player_cases.validate([SWORD], path)
    path.write_text(rows + "Sword,url,level: +1 Sharp 19\n", encoding="utf-8")
    player_cases.validate([SWORD], path)


def test_search_and_chat_distinguish_name_and_evidence():
    case = dict(SWORD, expected_entities=["Sword"], require_source=True)
    source = {"entity_name": "Sword", "text": "level: +10 Sharp", "source_url": "url"}
    response = {"answer": "19", "sources": [source], "insufficient_evidence": False, "needs_clarification": False}
    result = evaluate.check_case(case, [source])
    assert result["hit"] and not result["evidence_hit"]
    assert evaluate_chat.check_case(case, response) == ["missing matched evidence for Sword"]
    source["text"] = "level: +1 Sharp 19"
    assert evaluate.check_case(case, [source])["evidence_hit"]
    assert evaluate_chat.check_case(case, response) == []
    assert evaluate_chat.check_case(case, {**response, "answer": "190"}) == ["answer lacks '19'"]
    assert evaluate_chat.check_case(case, {**response, "answer": "See [19]"}) == ["answer lacks '19'"]


def test_followup_uses_history_without_an_extra_call(monkeypatch):
    case = next(c for c in CASES if c.get("history"))
    answer = Mock()
    monkeypatch.setattr(evaluate_chat, "get_client", lambda: None)
    monkeypatch.setattr(evaluate_chat, "answer_question", answer)
    evaluate_chat.run_case(None, case)
    answer.assert_called_once_with(None, None, case["query"], 5, None, history=case["history"], use_cache=False)


def test_raw_search_skips_history_and_negative_cases(monkeypatch):
    def fake_search(queries, *, search_tool):
        assert search_tool and [q["id"] for q in queries] == ["T1", "T2"]
        return {"groups": {"test": {}}, "results": [{"hit": True, "evidence_hit": False},
                                                    {"hit": False, "evidence_hit": False}]}

    monkeypatch.setattr(evaluate, "evaluate_cases", fake_search)
    monkeypatch.setattr(evaluate, "close_client", lambda: None)
    report = player_cases.measure_search([SWORD, dict(SWORD, id="T2"), *CASES[310:]])
    assert report["misses"] == ["T2"]
    assert report["entity_only"] == ["T1"]
    assert report["evidence_hits_at_5"] == 0


def test_short_selection_reports_p95_and_both_hits(monkeypatch):
    engine = Mock()
    engine.connect.return_value = nullcontext(Mock())
    clock = iter([0, 1, 1, 2, 2, 5])
    source = {"entity_name": "Sword", "text": "level: +1 Sharp 19", "source_url": "url"}
    monkeypatch.setattr(evaluate, "get_model", lambda: None)
    monkeypatch.setattr(evaluate, "get_engine", lambda: engine)
    monkeypatch.setattr(evaluate, "perf_counter", lambda: next(clock))
    monkeypatch.setattr(evaluate, "search_tool_items", lambda conn, query: [source])
    monkeypatch.setattr(evaluate, "close_client", lambda: None)
    report = player_cases.measure_search([SWORD, dict(SWORD, id="T2", query="Damage?")])
    assert report["p95_query_seconds"] == 3
    assert report["hits_at_5"] == report["evidence_hits_at_5"] == 2
    assert report["groups"]["test"] == {"cases": 2, "passed": 2, "evidence_hits": 2}
