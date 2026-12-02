from pathlib import Path
from typing import Any

from sqlalchemy.engine import Connection

from app.storage.media import read_image
from app.storage.postgres.media import get_image


def get_media(connection: Connection, image_id: str, root: Path) -> tuple[dict[str, Any], bytes] | None:
    row = get_image(connection, image_id)
    if row is None or row['review_status'] != 'approved':
        return None
    try:
        return row, read_image(root, row)
    except (OSError, ValueError, RuntimeError):
        # No source fetch, filesystem path, or replacement image leaks through a miss.
        return None
