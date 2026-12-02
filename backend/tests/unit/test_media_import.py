import pytest

from app.ingest.media_import import validate_manifest


def test_valid_manifest_converts_database_numbers(media_manifest):
    root, row, payload, _ = media_manifest
    result = validate_manifest(root)
    assert len(result) == 1
    assert result[0]['image_id'] == row['image_id']
    assert result[0]['byte_size'] == len(payload)
    assert (result[0]['width'], result[0]['height']) == (32, 24)


@pytest.mark.parametrize('field,value', [
    ('image_id', 'b' * 64), ('content_hash', 'b' * 64), ('kind', 'map'),
    ('review_status', 'anything'), ('caption', ''), ('caption', 'x' * 301),
    ('credit', ''), ('rights_note', ''), ('mime_type', 'text/html'), ('width', '999999'),
    ('local_path', '../outside.png'), ('local_path', '/etc/passwd'),
    ('original_image_url', 'http://127.0.0.1/x'),
])
def test_invalid_manifest_rejected(media_manifest, field, value):
    root, row, _, save = media_manifest
    save([{**row, field: value}])
    with pytest.raises(ValueError):
        validate_manifest(root)


def test_missing_or_changed_image_rejected(media_manifest):
    root, row, _, _ = media_manifest
    path = root / row['local_path']
    path.write_bytes(b'changed')
    with pytest.raises(ValueError):
        validate_manifest(root)
    path.unlink()
    with pytest.raises((ValueError, FileNotFoundError)):
        validate_manifest(root)


def test_pending_image_never_becomes_approved_during_validation(media_manifest):
    root, row, _, save = media_manifest
    save([{**row, 'review_status': 'pending', 'credit': '', 'rights_note': ''}])
    assert validate_manifest(root)[0]['review_status'] == 'pending'
