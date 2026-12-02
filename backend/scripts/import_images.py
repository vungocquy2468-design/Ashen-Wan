"""Import reviewed media mappings; no image download or Gemini calls."""
import argparse
import json
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from app.ingest.media_import import import_images, validate_manifest
from app.storage.postgres.connection import get_engine


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--media-dir', type=Path, default=Path(__file__).resolve().parents[2] / 'data/media')
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    try:
        if args.validate_only:
            result = {'rows': len(validate_manifest(args.media_dir))}
        else:
            engine = get_engine()
            try:
                with engine.begin() as connection:
                    result = import_images(connection, args.media_dir)
            finally:
                engine.dispose()
        print(json.dumps(result))
    except (ValueError, OSError) as error:
        parser.exit(1, f'Image import failed: {error}\n')
    except SQLAlchemyError:
        parser.exit(1, 'Image import failed: PostgreSQL error; transaction rolled back.\n')


if __name__ == '__main__':
    main()
