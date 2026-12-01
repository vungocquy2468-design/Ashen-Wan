import json
from pathlib import Path

import pytest

from scripts import evaluate_chat
from scripts.evaluate_chat import check_case


def response(answer="Damage is 190 [1].", names=("Sword",), clarify=False, insufficient=False, mode="structured",
             stats=()):
    return {"answer": answer, "needs_clarification": clarify, "insufficient_evidence": insufficient,
            "sources": [{"entity_name": name} for name in names], "mode": mode, "stats": list(stats)}


def test_comparison_needs_a_source_for_every_entity_agentic_mode_and_stats():
    case = {"expect": "answer", "entities": ["Sword", "Axe"], "expect_all_entities": True,
            "mode": "agentic", "expect_stats": True}
    assert check_case(case, response(names=("Sword", "Axe"), mode="agentic", stats=[{"entity": "Sword"}])) == []
    assert check_case(case, response(names=("Sword",), mode="agentic", stats=[{}])) == ["sources ['Sword'] miss ['Axe']"]
    assert check_case(case, response(names=("Sword", "Axe"), stats=[{}])) == ["mode structured instead of agentic"]
    assert check_case(case, response(names=("Sword", "Axe"), mode="agentic")) == ["no stat table"]


def test_answer_needs_expected_source_and_values():
    case = {"expect": "answer", "entities": ["Sword"], "contains": ["190"]}
    assert check_case(case, response()) == []
    assert check_case(case, response(names=("Other",)))
    assert check_case(case, response(answer="Damage is 19 [1]."))


@pytest.mark.parametrize("bad", [response(insufficient=True, names=()), response(clarify=True, names=())])
def test_refusing_or_asking_back_is_not_an_answer(bad):
    assert check_case({"expect": "answer"}, bad)


def test_unverified_answer_is_reported_as_a_citation_problem():
    unverified = {**response(insufficient=True, names=()), "unverified": True}
    assert check_case({"expect": "answer"}, unverified) == ["answered but no citation matched the evidence verbatim"]


def test_clarify_and_insufficient_expectations():
    assert check_case({"expect": "clarify"}, response(clarify=True, insufficient=True, names=())) == []
    assert check_case({"expect": "clarify"}, response())
    assert check_case({"expect": "insufficient"}, response(insufficient=True, names=())) == []
    assert check_case({"expect": "insufficient"}, response())


def test_transient_gemini_errors_are_retried_then_reported_separately(monkeypatch):
    calls = []

    def fail(*args):
        calls.append(args)
        raise evaluate_chat.GeminiError("quota", 429)

    monkeypatch.setattr(evaluate_chat, "answer_question", fail)
    monkeypatch.setattr(evaluate_chat, "get_client", lambda: None)
    monkeypatch.setattr(evaluate_chat, "sleep", lambda seconds: None)
    result, error = evaluate_chat.run_case(None, {"query": "q"}, retries=2, wait=0)
    assert result is None and "429" in error and len(calls) == 3


def test_fixture_cases_are_well_formed():
    path = Path(__file__).parents[1] / "fixtures" / "chat_cases.json"
    cases = json.loads(path.read_text(encoding="utf-8"))
    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        assert case["expect"] in ("answer", "clarify", "insufficient") and case["query"].strip()
        assert case["expect"] != "answer" or case.get("entities")
        assert case.get("mode") in (None, "structured", "hybrid", "semantic", "agentic")
