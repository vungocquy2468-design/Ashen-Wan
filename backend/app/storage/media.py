"""Read bounded, hash-checked local assets without requiring Pillow at runtime."""
from hashlib import sha256
from pathlib import Path
import re
from typing import Any

EXTENSIONS = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp'}
MAX_BYTES = 5 * 1024 * 1024


def read_image(root: Path, row: dict[str, Any]) -> bytes:
    digest, mime = row['content_hash'], row['mime_type']
    if not re.fullmatch('[0-9a-f]{64}', digest) or mime not in EXTENSIONS:
        raise ValueError('Invalid image metadata')
    expected = f'images/{digest}.{EXTENSIONS[mime]}'
    if row['local_path'] != expected:
        raise ValueError('Invalid image path')
    root = root.resolve()
    path = root / expected
    if path.is_symlink() or not path.resolve().is_relative_to(root / 'images'):
        raise ValueError('Image path leaves the media directory')
    if not 0 < row['byte_size'] <= MAX_BYTES or path.stat().st_size != row['byte_size']:
        raise ValueError('Image size differs')
    with path.open('rb') as stream:
        payload = stream.read(MAX_BYTES + 1)
    if len(payload) != row['byte_size'] or sha256(payload).hexdigest() != digest:
        raise ValueError('Image hash differs')
    return payload
