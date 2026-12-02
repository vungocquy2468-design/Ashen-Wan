"""Apply an explicit image-ID review file after viewing each image and its source."""
import argparse
from collections import Counter
import json
from pathlib import Path

from app.ingest.media import review_images
from app.ingest.media_catalog import targets


def main() -> None:
    repository = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=repository / 'data/categories_vs1')
    parser.add_argument('--media-dir', type=Path, default=repository / 'data/media')
    parser.add_argument('--review-file', type=Path, required=True)
    parser.add_argument('--credit', required=True)
    parser.add_argument('--rights-note', required=True)
    args = parser.parse_args()
    decisions = json.loads(args.review_file.read_text(encoding='utf-8-sig'))
    if not isinstance(decisions, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in decisions.items()):
        parser.error('Review file must map each image_id to approved or rejected')
    rows = review_images(args.media_dir, decisions, args.credit, args.rights_note, entities=targets(args.data_dir))
    print(json.dumps(dict(Counter(row['review_status'] for row in rows))))


if __name__ == '__main__':
    main()
