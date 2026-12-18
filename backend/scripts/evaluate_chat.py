"""Bộ hồi quy cho POST /api/chat: chạy toàn bộ câu hỏi sau mỗi lần sửa RAG.

Mỗi case khai báo kết quả mong đợi (answer, clarify hoặc insufficient). Trường tùy chọn:
entities/contains (nguồn và chữ/số phải có), expect_all_entities (nguồn có mọi đối tượng),
mode (ví dụ "agentic"), expect_stats (phải có bảng chỉ số). Lỗi dịch vụ
OpenAI (429/5xx) được báo riêng; evaluator không tự retry lỗi hoặc chạy lại case.
Service có thể bắt đầu lại agent một lần khi thiếu thông tin/nguồn; số lượt và usage tính cả hai lần.

Báo cáo ghi số lượt agent đã dùng cho từng câu. --judge: thêm một request mỗi câu đã trả lời
để OpenAI chấm độ trung thực/đầy đủ so với nguồn (LLM-as-judge, chỉ chạy offline, không chạy trong API).
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from time import perf_counter, sleep

from pydantic import BaseModel, Field
from sqlalchemy import text

from app.rag.embeddings import get_model
from app.rag.generator import ModelError, request_json
from app.services.chat_service import INSUFFICIENT, answer_question
from app.storage.postgres.connection import get_engine
from app.storage.qdrant.client import close_client, get_client
from app.telemetry import chat_measurement
from scripts.evidence_checks import contains, equivalent_targets, load_alternatives, supports

JUDGE_PROMPT = Path(__file__).with_name("judge_prompt.md")


class Verdict(BaseModel):
    faithful: bool = Field(description="Every claim in the answer is supported by the sources")
    complete: bool = Field(description="The answer covers what the question asks, as far as sources allow")
    note: str = Field(max_length=300, description="Short reason, empty when both are true")


def judge(case, response):
    """LLM-as-judge: 1 request. Chỉ chấm câu đã trả lời có nguồn."""
    payload = {"question": case["query"], "answer": response["answer"],
               "sources": [{"id": source["id"], "entity": source["entity_name"], "text": source["text"][:1500]}
                           for source in response["sources"]]}
    if case.get("history"):
        payload["history"] = case["history"]
    with chat_measurement():
        return request_json(JUDGE_PROMPT.read_text(encoding="utf-8"), payload, Verdict).model_dump()


def check_case(case: dict, response: dict, *, alternatives: dict | None = None) -> list[str]:
    """Trả danh sách lý do sai; rỗng nghĩa là đạt."""
    expect, problems = case["expect"], []
    clarified, insufficient = response["needs_clarification"], response["insufficient_evidence"]
    # Sau khi hết lượt, service cũng bật needs_clarification cho lời từ chối cố định.
    if insufficient and response["answer"] == INSUFFICIENT and not response["sources"]:
        clarified = False
    if response.get("unverified"):
        return ["answered but no citation matched the evidence verbatim"]
    if expect == "clarify":
        if not clarified:
            problems.append("expected a clarifying question")
    elif clarified:
        problems.append("asked to clarify instead of answering")
    elif expect == "insufficient":
        if not insufficient:
            problems.append("answered although no evidence should support it")
    else:
        if insufficient or not response["sources"]:
            problems.append("refused although evidence exists")
        names = {source["entity_name"] for source in response["sources"]}
        answer = re.sub(r"\[\d+\]", "", response["answer"])
        equivalent = equivalent_targets(response, answer, alternatives or {})
        if case.get("expect_all_entities"):
            # Câu so sánh/nhiều bước: phải trích nguồn của TỪNG đối tượng, không chỉ một.
            if missing := sorted(set(case["entities"]) - names - equivalent):
                problems.append(f"sources {sorted(names)} miss {missing}")
        elif case.get("entities") and not (names | equivalent) & set(case["entities"]):
            problems.append(f"sources {sorted(names)} miss {case['entities']}")
        for name, terms in case.get("source_terms", {}).items():
            if name in names - equivalent and not any(supports(source, name, terms) for source in response["sources"]):
                problems.append(f"missing matched evidence for {name}")
        if case.get("mode") and response["mode"] != case["mode"]:
            problems.append(f"mode {response['mode']} instead of {case['mode']}")
        if case.get("expect_stats") and not response.get("stats"):
            problems.append("no stat table")
        # A citation such as [2] is not an answer about the number of spell slots.
        problems += [f"answer lacks {value!r}" for value in case.get("contains", []) if not contains(answer, value)]
    return problems


def run_case(connection, case):
    try:
        context = {"history": case["history"]} if case.get("history") else {}
        response = answer_question(connection, get_client(), case["query"], 5, case.get("table_name"),
                                   use_cache=False, **context)
        return response.model_dump(), None
    except ModelError as error:
        # Transport already retries inside its turn; never restart the whole question.
        return None, f"OpenAI {error.status_code}: {error}"


def evaluate(cases_path, *, only=None, delay=4.0, use_judge=False):
    cases = json.loads(Path(cases_path).read_text(encoding="utf-8"))
    alternatives = load_alternatives(Path(cases_path), cases)
    if only:
        cases = [case for case in cases if case["id"] in only]
    if not cases:
        raise ValueError("No chat cases selected")
    get_model()
    engine = get_engine()
    results, groups = [], {}
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            for index, case in enumerate(cases):
                if index:
                    sleep(delay)
                started = perf_counter()
                response, error = run_case(connection, case)
                problems = check_case(case, response) if response else []
                reviewed = check_case(case, response, alternatives=alternatives.get(case["id"])) if response else []
                verdict = None
                if use_judge and response and response["sources"]:
                    try:
                        verdict = judge(case, response)
                    except ModelError as judge_error:
                        verdict = {"error": str(judge_error)}
                    if verdict.get("faithful") is False:
                        problems.append(f"judge: unfaithful ({verdict.get('note', '')})")
                        reviewed.append(problems[-1])
                status = "error" if error else "fail" if problems else "pass"
                group = groups.setdefault(case["group"], {"pass": 0, "fail": 0, "error": 0})
                group[status] += 1
                results.append({"id": case["id"], "status": status, "problems": problems or ([error] if error else []),
                                "pass_with_alternatives": bool(response) and not error and not reviewed,
                                "seconds": round(perf_counter() - started, 2),
                                "requests": (response or {}).get("requests", 0), "steps": (response or {}).get("steps", []),
                                "judge": verdict, "answer": (response or {}).get("answer", "")[:300]})
                print(f"{case['id']:>4} {status:5} {'; '.join(results[-1]['problems'])}", flush=True)
    finally:
        engine.dispose()
    totals = {status: sum(group[status] for group in groups.values()) for status in ("pass", "fail", "error")}
    requests = [result["requests"] for result in results if result["status"] != "error"]
    return {"cases": len(cases), **totals, "groups": groups,
            "pass_with_alternatives": sum(item["pass_with_alternatives"] for item in results),
            "equivalent_only": [item["id"] for item in results
                                if item["status"] == "fail" and item["pass_with_alternatives"]],
            "agent_requests": {"total": sum(requests), "average": round(sum(requests) / max(len(requests), 1), 2),
                               "max": max(requests, default=0), "by_rounds": dict(sorted(Counter(requests).items()))},
            "results": results,
            "failures": [result for result in results if result["status"] != "pass"]}


def main():
    parser = argparse.ArgumentParser(description="Regression-test /api/chat answers against expected outcomes")
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--only", nargs="*", help="Run only these case IDs")
    parser.add_argument("--delay", type=float, default=4.0, help="Seconds between cases to respect OpenAI quota")
    parser.add_argument("--judge", action="store_true", help="Also grade answers with OpenAI (+1 request per case)")
    args = parser.parse_args()
    try:
        report = evaluate(args.cases, only=args.only, delay=args.delay, use_judge=args.judge)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        close_client()
    raise SystemExit(1 if report["fail"] else 0)


if __name__ == "__main__":
    main()
