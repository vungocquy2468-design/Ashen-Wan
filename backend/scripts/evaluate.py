import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from sqlalchemy import text

from app.rag.embeddings import get_model
from app.rag.retriever import retrieve
from app.storage.postgres.connection import get_engine
from app.storage.qdrant.client import close_client, get_client


def evaluate(cases_path):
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
                items = retrieve(connection, get_client(), case["query"], limit=5)["items"]
                timings.append(perf_counter() - started)
                names = [item["entity_name"] for item in items]
                results.append({"query": case["query"], "hit": bool(set(names) & set(case["expected_entities"])),
                                "top_entities": names})
        hits = sum(result["hit"] for result in results)
        return {"cases": len(cases), "hits_at_5": hits, "hit_rate_at_5": hits / len(cases),
                "model_load_seconds": round(load_seconds, 3), "median_query_seconds": round(median(timings), 3),
                "results": results}
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description="Evaluate top-5 entity retrieval from a JSON question set")
    parser.add_argument("--cases", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(evaluate(args.cases), indent=2))
    finally:
        close_client()


if __name__ == "__main__":
    main()
