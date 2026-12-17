import json
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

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


def test_fixed_refusal_after_restart_is_not_a_model_clarification():
    refusal = response(answer=evaluate_chat.INSUFFICIENT, clarify=True, insufficient=True, names=())
    assert check_case({"expect": "insufficient"}, refusal) == []
    assert check_case({"expect": "clarify"}, refusal)
    assert check_case({"expect": "insufficient"}, {**refusal, "answer": "Which weapon?"})
    assert check_case({"expect": "insufficient"}, {**refusal, "unverified": True})


def test_provider_failure_is_reported_without_restarting_the_whole_question(monkeypatch):
    calls = []

    def fail(*args, **kwargs):
        assert kwargs == {"use_cache": False}
        calls.append(args)
        raise evaluate_chat.ModelError("quota", 429)

    monkeypatch.setattr(evaluate_chat, "answer_question", fail)
    monkeypatch.setattr(evaluate_chat, "get_client", lambda: None)
    monkeypatch.setattr(evaluate_chat, "sleep", lambda seconds: None)
    result, error = evaluate_chat.run_case(None, {"query": "q"})
    assert result is None and "429" in error and len(calls) == 1


def test_fixture_cases_are_well_formed():
    path = Path(__file__).parents[1] / "fixtures" / "chat_cases.json"
    cases = json.loads(path.read_text(encoding="utf-8"))
    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        assert case["expect"] in ("answer", "clarify", "insufficient") and case["query"].strip()
        assert case["expect"] != "answer" or case.get("entities")
        assert case.get("mode") in (None, "structured", "hybrid", "semantic", "agentic")


def test_report_keeps_successful_cases_and_round_distribution(tmp_path, monkeypatch):
    cases = [{"id": str(turns), "group": "rounds", "query": "question", "expect": "answer"}
             for turns in (1, 2, 3)]
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(cases), encoding="utf-8")
    engine = Mock()
    engine.connect.return_value = nullcontext(Mock())
    monkeypatch.setattr(evaluate_chat, "get_model", lambda: None)
    monkeypatch.setattr(evaluate_chat, "get_engine", lambda: engine)
    monkeypatch.setattr(evaluate_chat, "run_case", lambda connection, case:
                        ({**response(), "requests": int(case["id"]), "steps": ["final_answer"]}, None))

    report = evaluate_chat.evaluate(path, delay=0)

    assert report["pass"] == 3 and report["failures"] == []
    assert report["agent_requests"]["by_rounds"] == {1: 1, 2: 1, 3: 1}
    assert [(item["id"], item["requests"], item["steps"]) for item in report["results"]] == [
        (str(turns), turns, ["final_answer"]) for turns in (1, 2, 3)]


def test_offline_judge_has_its_own_usage_context(monkeypatch):
    from app.telemetry import current_metrics
    seen = []

    def judge_request(prompt, payload, model):
        metrics = current_metrics()
        assert metrics is not None
        metrics.input_tokens += 100
        seen.append(metrics)
        return model(faithful=True, complete=True, note="")

    monkeypatch.setattr(evaluate_chat, "request_json", judge_request)
    result = evaluate_chat.judge({"query": "Q"}, {"answer": "A", "sources": []})
    assert result["faithful"] and seen[0].input_tokens == 100
    assert current_metrics() is None
