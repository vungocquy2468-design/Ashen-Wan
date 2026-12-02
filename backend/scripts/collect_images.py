"""Collect one reviewed image at a time; no database or Gemini calls."""
import argparse
import json
from pathlib import Path

import httpx

from app.ingest.media import approve_image, collect_image, image_candidates, load_entity


def main() -> None:
    repository = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=repository / 'data/categories_vs1')
    parser.add_argument('--media-dir', type=Path, default=repository / 'data/media')
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('list', 'download'):
        subparser = commands.add_parser(command)
        subparser.add_argument('--table', default='items')
        subparser.add_argument('--entity-id', required=True)
        if command == 'download':
            subparser.add_argument('--image-url', required=True)
            subparser.add_argument('--caption', required=True)
    review = commands.add_parser('approve', help='Only after visually reviewing the file and source')
    review.add_argument('--image-id', required=True)
    review.add_argument('--table', default='items')
    review.add_argument('--entity-id', required=True)
    review.add_argument('--credit', required=True)
    review.add_argument('--rights-note', required=True)
    args = parser.parse_args()
    try:
        if args.command == 'approve':
            entity = load_entity(args.data_dir, args.table, args.entity_id)
            result = approve_image(args.media_dir, args.image_id, args.credit, args.rights_note, entity=entity)
        else:
            entity = load_entity(args.data_dir, args.table, args.entity_id)
            with httpx.Client(trust_env=False, headers={'User-Agent': 'Ashen-Wan media collector/1.0'}) as client:
                result = (image_candidates(client, entity) if args.command == 'list' else
                          collect_image(client, entity, args.media_dir, args.image_url, args.caption))
        # JSON escapes preserve Vietnamese values even on legacy Windows stdout encodings.
        print(json.dumps(result, ensure_ascii=True, indent=2))
    except (ValueError, OSError, httpx.HTTPError) as error:
        parser.exit(1, f'Media collection failed: {error}\n')


if __name__ == '__main__':
    main()
