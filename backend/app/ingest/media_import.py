"""Validate every file before writing image mappings in the caller's transaction."""
from pathlib import Path
from typing import Any

from sqlalchemy.engine import Connection

from app.ingest.media import read_manifest, validate_image_record
from app.storage.postgres.media import save_images


def validate_manifest(root: Path) -> list[dict[str, Any]]:
    if not (root / 'entity_images.csv').exists():
        raise ValueError('Image manifest does not exist')
    rows = read_manifest(root)
    result = []
    for row in rows:
        validate_image_record(root, row)
        result.append({**row, **{key: int(row[key]) for key in ('byte_size', 'width', 'height')}})
    return result


def import_images(connection: Connection, root: Path) -> dict[str, int]:
    rows = validate_manifest(root)
    save_images(connection, rows)
    return {'rows': len(rows), **{status: sum(row['review_status'] == status for row in rows)
                                for status in ('approved', 'pending', 'rejected')}}
