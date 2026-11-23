import argparse
import json
import logging

from app.ingest.indexer import index_vectors
from app.storage.qdrant.client import close_client


def main():
    parser = argparse.ArgumentParser(description="Index PostgreSQL chunks into Qdrant using Qwen embeddings")
    parser.add_argument("--limit", type=int, help="Index only the first N chunks for a small trial")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    logging.getLogger("app.ingest.indexer").setLevel(logging.INFO)
    try:
        print(json.dumps(index_vectors(args.limit), indent=2))
    finally:
        close_client()


if __name__ == "__main__":
    main()
