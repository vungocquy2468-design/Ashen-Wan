"""Chấm lại phản hồi đầy đủ đã lưu ở local. Không khởi tạo model, kết nối DB hay gọi API."""
import argparse
import json
from pathlib import Path
import re

from app.rag.agent.numbers import unmatched_numbers
from scripts.evaluate_chat import check_case
from scripts.evidence_checks import load_alternatives


def rescore(cases_path: Path, responses_path: Path) -> dict:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    rules = load_alternatives(cases_path, cases)
    rows = [json.loads(line) for line in responses_path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    saved = {row["id"]: row for row in rows}
    if len(saved) != len(rows) or set(saved) != {c["id"] for c in cases}:
        raise ValueError("Expected one saved response per case ID")
    strict, equivalent, errors, numbers, unmarked, untranslated = [], [], [], {}, [], []
    for case in cases:
        key = case["id"]
        row = saved[key]
        if row["query"] != case["query"]:
            raise ValueError(f"{key}: question differs from fixture")
        response = row["response"]
        if row.get("error") or not response:
            errors.append(key)
            continue
        if not check_case(case, response):
            strict.append(key)
        elif not check_case(case, response, alternatives=rules.get(key)):
            equivalent.append(key)
        sources, answer = response["sources"], response["answer"]
        if not sources:
            continue
        if missing := unmatched_numbers(answer, [s["text"] for s in sources]):
            numbers[key] = sorted(missing)
        used = set(re.findall(r"\[(\d+)\]", answer))
        if any(str(s["id"]) not in used for s in sources):
            unmarked.append(key)
        if any(not (s.get("text_vi") or "").strip() for s in sources):
            untranslated.append(key)
    return {"cases": len(cases), "pass": len(strict), "pass_with_alternatives": len(strict) + len(equivalent),
            "equivalent_only": equivalent, "errors": errors, "unmatched_numbers": numbers,
            "unmarked_sources": unmarked, "missing_translations": untranslated}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--responses", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(rescore(args.cases, args.responses), indent=2, ensure_ascii=False))
