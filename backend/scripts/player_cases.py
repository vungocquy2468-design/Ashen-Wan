"""Validate the player suite against local CSVs or measure search without calling a chat model."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from typing import Any
import unicodedata

from scripts.evidence_checks import contains, load_alternatives, supports, supports_alternative

Case = dict[str, Any]


def validate(cases: list[Case], chunks: Path | None = None, *, alternatives: dict | None = None) -> None:
    if not cases:
        raise ValueError("Empty suite")
    seen_ids, seen_queries = set(), set()
    required = defaultdict(list)
    for case in cases:
        key = case["id"]
        query = unicodedata.normalize("NFC", " ".join(case["query"].casefold().split())).rstrip(" ?!.")
        if not key.strip() or key in seen_ids or not query or query in seen_queries:
            raise ValueError(f"{key}: empty or duplicate ID/question")
        seen_ids.add(key)
        seen_queries.add(query)
        if not case["group"].strip() or case["expect"] not in {"answer", "clarify", "insufficient"}:
            raise ValueError(f"{key}: invalid group or expectation")
        history = case.get("history", [])
        if len(history) > 2 or any(not h["question"].strip() for h in history):
            raise ValueError(f"{key}: invalid history")
        if case["expect"] != "answer":
            if any(field in case for field in ("entities", "source_terms", "contains", "expect_stats",
                                               "expect_all_entities")):
                raise ValueError(f"{key}: unexpected answer constraints")
            continue
        values = case.get("contains", [])
        if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
            raise ValueError(f"{key}: invalid answer values")
        names = case["entities"]
        if (not names or set(names) != set(case["source_terms"]) or len(set(names)) != len(names)
                or (len(names) > 1 and not case.get("expect_all_entities"))):
            raise ValueError(f"{key}: inconsistent source targets")
        for name, terms in case["source_terms"].items():
            if not isinstance(terms, list) or not terms or not all(t.strip() for t in terms):
                raise ValueError(f"{key}: missing evidence terms for {name}")
            required[name].append((key, terms))

    if chunks is None:
        return
    pending = {(key, name) for name, checks in required.items() for key, _ in checks}
    pending_alts = {(case["id"], name, i): rule for case in cases
                    for name, rules in (alternatives or {}).get(case["id"], {}).items()
                    for i, rule in enumerate(rules)}
    values = {case["id"]: set(case.get("contains", [])) for case in cases}
    with chunks.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            name = row["entity_name"]
            if pending_alts:
                pending_alts = {k: r for k, r in pending_alts.items() if not supports_alternative(row, r)}
            for key, terms in required.get(name, ()):
                if (key, name) not in pending and not values[key]:
                    continue
                if supports(row, name, terms):
                    pending.discard((key, name))
                    values[key] = {v for v in values[key] if not contains(row["text"], v)}
    missing = {key: sorted(v) for key, v in values.items() if v}
    if pending_alts:
        raise ValueError(f"Missing alternative sources {sorted(pending_alts)}")
    if pending or missing:
        raise ValueError(f"Missing sources {sorted(pending)}, missing values {missing}")


def measure_search(cases: list[Case]) -> dict:
    from scripts.evaluate import close_client, evaluate_cases

    # A single raw query cannot resolve a pronoun from history or decide to abstain.
    selected = [c for c in cases if c["expect"] == "answer" and not c.get("history")]
    if not selected:
        raise ValueError("No standalone answer questions selected")
    queries = [dict(c, expected_entities=c["entities"], require_source=True) for c in selected]
    try:
        report = evaluate_cases(queries, search_tool=True)
    finally:
        close_client()
    results = report.pop("results")
    report["evidence_hits_at_5"] = sum(r["evidence_hit"] for r in results)
    report["misses"], report["entity_only"] = [], []
    for case, result in zip(selected, results, strict=True):
        group = report["groups"][case["group"]]
        group["evidence_hits"] = group.get("evidence_hits", 0) + int(result["evidence_hit"])
        if not result["hit"]:
            report["misses"].append(case["id"])
        elif not result["evidence_hit"]:
            report["entity_only"].append(case["id"])
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--search", action="store_true")
    parser.add_argument("--group")
    parser.add_argument("--only", nargs="+")
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    alternatives = load_alternatives(args.cases, cases)
    if args.group:
        cases = [c for c in cases if c["group"] == args.group]
    if args.only:
        if unknown := set(args.only) - {c["id"] for c in cases}:
            parser.error(f"Unknown IDs in selection: {sorted(unknown)}")
        cases = [c for c in cases if c["id"] in args.only]
    validate(cases, args.chunks, alternatives=alternatives)
    print(json.dumps({"validated": len(cases), "groups": Counter(c["group"] for c in cases),
                      "expect": Counter(c["expect"] for c in cases)}, indent=2), flush=True)
    if args.search:
        print(json.dumps(measure_search(cases), indent=2))


if __name__ == "__main__":
    main()
