"""Collect supported entity groups sequentially; downloading never approves an image."""
import argparse
import json
from pathlib import Path

import httpx

from app.ingest.media_catalog import TABLES, collect_catalog, targets, write_report


def main() -> None:
    repository = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=repository / 'data/categories_vs1')
    parser.add_argument('--media-dir', type=Path, default=repository / 'data/media')
    parser.add_argument('--tables', nargs='+', choices=TABLES, default=TABLES)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--delay', type=float, default=0.1)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be positive')
    if args.delay < 0:
        parser.error('--delay must be nonnegative')
    report_path = args.report or args.media_dir / 'reports/catalog.json'
    if report_path.resolve() == (args.media_dir / 'entity_images.csv').resolve():
        parser.error('Report must not overwrite the image manifest')
    entities = targets(args.data_dir, args.tables)
    if args.limit:
        entities = entities[:args.limit]

    def checkpoint(results):
        write_report(report_path, entities, results)
        if len(results) % 25 == 0 or len(results) == len(entities):
            print(json.dumps({'processed': len(results), 'targets': len(entities), 'last_status': results[-1]['status']}), flush=True)

    with httpx.Client(trust_env=False, headers={'User-Agent': 'Ashen-Wan media collector/1.0'}) as client:
        result = collect_catalog(client, args.media_dir, entities, delay=args.delay, progress=checkpoint)
    report = write_report(report_path, entities, result)
    print(json.dumps({'targets': report['targets'], 'groups': report['groups']}, ensure_ascii=True))


if __name__ == '__main__':
    main()
