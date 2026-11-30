import argparse
import json
import re
from pathlib import Path
from statistics import median
from time import perf_counter

from sqlalchemy import text

from app.rag.embeddings import get_model
from app.rag.evidence import gather_evidence
from app.rag.retriever import retrieve
from app.storage.postgres.connection import get_engine
from app.storage.qdrant.client import close_client, get_client


def check_case(case, items):
    fields = case.get("expected_fields", {})
    names = case.get("expected_entities", [])

    def matches(item):
        if item.get("entity_name") not in names:
            return False
        if any(item.get(key) != value for key, value in fields.items()):
            return False
        if case.get("require_source") and not item.get("source_url"):
            return False
        for key, value in case.get("expected_facts", {}).items():
            fact = (item.get("facts") or {}).get(key)
            if fact is not None:
                if str(fact) != value:
                    return False
            elif not re.search(re.escape(key + ": " + value) + r"(?![\w.])", item.get("text", "")):
                return False
        return True

    if case.get("expect_empty"):
        hit = not items
    elif case.get("expect_all_entities"):
        # Câu so sánh/nhiều bước: phải có bằng chứng cho từng đối tượng, không chỉ một.
        found = {item["entity_name"] for item in items if matches(item)}
        hit = set(names) <= found
    elif fields:
        hit = bool(items) and all(matches(item) for item in items)
    else:
        hit = any(matches(item) for item in items)
    return {"query": case["query"], "group": case.get("group", "semantic"), "hit": hit,
            "top_entities": [item["entity_name"] for item in items],
            "top_variants": [{key: item.get(key) for key in ("table_name", "level", "infusion")} for item in items]}


def evaluate(cases_path, *, semantic_only=False, agentic=False):
    """agentic=True: chấm bằng chứng gộp pipeline + planner, đúng như /api/chat gửi Gemini (B5)."""
    cases = json.loads(Path(cases_path).read_text(encoding="utf-8"))
    if not cases:
        raise ValueError("Evaluation cases must not be empty")
    started = perf_counter()
    get_model()
    load_seconds = perf_counter() - started
    engine = get_engine()
    results, timings = [], []
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            for case in cases:
                started = perf_counter()
                retrieved = retrieve(connection, get_client(), case["query"], limit=5, semantic_only=semantic_only)
                gathered = gather_evidence(connection, get_client(), case["query"], retrieved, agentic=agentic)
                timings.append(perf_counter() - started)
                result = check_case(case, gathered.items if agentic else retrieved["items"])
                results.append(result | {"agentic": gathered.agentic, "stat_rows": len(gathered.stats)})
        hits = sum(result["hit"] for result in results)
        groups = {}
        for result in results:
            group = groups.setdefault(result["group"], {"cases": 0, "passed": 0})
            group["cases"] += 1
            group["passed"] += int(result["hit"])
        return {"mode": "semantic" if semantic_only else "agentic" if agentic else "hybrid", "groups": groups,
                "agentic_cases": sum(result["agentic"] for result in results),
                "cases": len(cases), "hits_at_5": hits, "hit_rate_at_5": hits / len(cases),
                "model_load_seconds": round(load_seconds, 3), "median_query_seconds": round(median(timings), 3),
                "p95_query_seconds": round(sorted(timings)[int(len(timings) * 0.95) - 1], 3),
                "results": results}
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description="Evaluate entity, exact variant and fact retrieval")
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--compare", action="store_true", help="Also evaluate the original semantic-only baseline")
    parser.add_argument("--agentic", action="store_true", help="Score pipeline + planner evidence, as /api/chat uses")
    args = parser.parse_args()
    try:
        result = evaluate(args.cases, agentic=args.agentic)
        if args.compare:
            result["baseline"] = evaluate(args.cases, semantic_only=True)
        print(json.dumps(result, indent=2))
    finally:
        close_client()


if __name__ == "__main__":
    main()
