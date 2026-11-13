import argparse
import json
from pathlib import Path

from app.ingest.pipeline import ingest


def main():
    parser = argparse.ArgumentParser(description="Validate and import the CSV snapshot into PostgreSQL")
    parser.add_argument("--data-dir", type=Path,
                        default=Path(__file__).resolve().parents[2] / "data/categories_vs1")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    counts = ingest(args.data_dir, validate_only=args.validate_only)
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
