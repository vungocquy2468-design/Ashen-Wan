import argparse
import json
from math import ceil
import re
from pathlib import Path
from statistics import median
from time import perf_counter

from sqlalchemy import text

from app.rag.embeddings import get_model
from app.rag.agent.tools import SearchParams, ToolContext, search
from app.rag.retriever import retrieve
from app.storage.postgres.connection import get_engine
from app.storage.qdrant.client import close_client, get_client
from scripts.evidence_checks import supports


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
    extra = {}
    if case.get("source_terms"):
        extra["evidence_hit"] = all(
            any(supports(item, name, terms) for item in items)
            for name, terms in case["source_terms"].items()
        )
    return {"query": case["query"], "group": case.get("group", "semantic"), "hit": hit, **extra,
            "top_entities": [item["entity_name"] for item in items],
            "top_variants": [{key: item.get(key) for key in ("table_name", "level", "infusion")} for item in items]}


def search_tool_items(connection, query):
    """Công cụ search của agent (hybrid: full-text + vector, RRF), dùng nguyên câu hỏi làm chuỗi tìm kiếm.

    Agent thật tự viết chuỗi tìm kiếm nên thường tốt hơn; đây là mức sàn của riêng công cụ.
    """
    ctx = ToolContext(connection, get_client())
    search(ctx, SearchParams(query=query[:300], limit=5))
    return list(ctx.evidence.items.values())


def evaluate(cases_path, *, semantic_only=False, search_tool=False):
    """search_tool=True: chấm công cụ search của agent thay cho pipeline retrieve() (dùng cho /api/search)."""
    cases = json.loads(Path(cases_path).read_text(encoding="utf-8"))
    return evaluate_cases(cases, semantic_only=semantic_only, search_tool=search_tool)


def evaluate_cases(cases: list[dict], *, semantic_only: bool = False, search_tool: bool = False) -> dict:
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
                if search_tool:
                    items = search_tool_items(connection, case["query"])
                else:
                    items = retrieve(connection, get_client(), case["query"], limit=5, semantic_only=semantic_only)["items"]
                timings.append(perf_counter() - started)
                results.append(check_case(case, items))
        hits = sum(result["hit"] for result in results)
        groups = {}
        for result in results:
            group = groups.setdefault(result["group"], {"cases": 0, "passed": 0})
            group["cases"] += 1
            group["passed"] += int(result["hit"])
        return {"mode": "semantic" if semantic_only else "search_tool" if search_tool else "hybrid", "groups": groups,
                "cases": len(cases), "hits_at_5": hits, "hit_rate_at_5": hits / len(cases),
                "model_load_seconds": round(load_seconds, 3), "median_query_seconds": round(median(timings), 3),
                "p95_query_seconds": round(sorted(timings)[ceil(len(timings) * 0.95) - 1], 3),
                "results": results}
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description="Evaluate entity, exact variant and fact retrieval")
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--compare", action="store_true", help="Also evaluate the original semantic-only baseline")
    parser.add_argument("--search-tool", action="store_true", help="Score the agent search tool (question as query)")
    args = parser.parse_args()
    try:
        result = evaluate(args.cases, search_tool=args.search_tool)
        if args.compare:
            result["baseline"] = evaluate(args.cases, semantic_only=True)
        print(json.dumps(result, indent=2))
    finally:
        close_client()


if __name__ == "__main__":
    main()
