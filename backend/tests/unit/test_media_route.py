import os

from fastapi.testclient import TestClient
import pytest

from app.api.dependencies import get_connection
from app.config import settings
from app.main import app
from app.services import media_service


@pytest.fixture
def media_client(media_manifest, monkeypatch):
    root, row, payload, _ = media_manifest
    stored = {**row, **{key: int(row[key]) for key in ('byte_size', 'width', 'height')}}
    monkeypatch.setattr(settings, 'media_dir', root)
    monkeypatch.setattr(media_service, 'get_image', lambda connection, image_id: stored if image_id == row['image_id'] else None)
    app.dependency_overrides[get_connection] = lambda: None
    try:
        with TestClient(app) as client:
            yield client, stored, payload
    finally:
        app.dependency_overrides.clear()


def test_media_returns_exact_bytes_and_safe_cache_headers(media_client):
    client, row, payload = media_client
    response = client.get('/api/media/' + row['image_id'])
    assert response.status_code == 200
    assert response.content == payload
    assert response.headers['content-type'] == 'image/png'
    assert response.headers['etag'] == f'"{row["content_hash"]}"'
    assert response.headers['cache-control'] == 'private, max-age=600, must-revalidate'
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert response.headers['content-disposition'] == 'inline'


@pytest.mark.parametrize('identifier', ['bad', 'a' * 63, 'z' * 64, 'A' * 64])
def test_invalid_image_id_is_422(media_client, monkeypatch, identifier):
    client, _, _ = media_client
    monkeypatch.setattr(media_service, 'get_image', lambda *args: pytest.fail('Invalid ID reached database'))
    assert client.get('/api/media/' + identifier).status_code == 422


def test_unknown_image_is_404(media_client):
    client, _, _ = media_client
    response = client.get('/api/media/' + 'b' * 64)
    assert response.status_code == 404
    assert response.headers['cache-control'] == 'no-store'


@pytest.mark.parametrize('status', ['pending', 'rejected'])
def test_non_approved_image_is_never_returned(media_client, status):
    client, row, _ = media_client
    row['review_status'] = status
    assert client.get('/api/media/' + row['image_id']).status_code == 404


def test_missing_or_changed_file_is_404_even_with_old_etag(media_client):
    client, row, _ = media_client
    path = settings.media_dir / row['local_path']
    path.write_bytes(b'changed')
    headers = {'If-None-Match': f'"{row["content_hash"]}"'}
    assert client.get('/api/media/' + row['image_id'], headers=headers).status_code == 404
    path.unlink()
    assert client.get('/api/media/' + row['image_id']).status_code == 404


@pytest.mark.parametrize('path', ['../outside.png', '/etc/passwd', 'images/unknown.png'])
def test_registered_bad_path_is_not_served(media_client, path):
    client, row, _ = media_client
    row['local_path'] = path
    assert client.get('/api/media/' + row['image_id']).status_code == 404


def test_junction_or_symlink_outside_root_is_not_served(media_client, tmp_path):
    client, row, payload = media_client
    outside = tmp_path / 'outside'
    outside.mkdir()
    (outside / (settings.media_dir / row['local_path']).name).write_bytes(payload)
    folder = settings.media_dir / 'images'
    (settings.media_dir / row['local_path']).unlink()
    folder.rmdir()
    try:
        folder.symlink_to(outside, target_is_directory=True)
    except OSError:
        if os.name != 'nt':
            raise
        import _winapi
        _winapi.CreateJunction(str(outside), str(folder))
    assert client.get('/api/media/' + row['image_id']).status_code == 404


@pytest.mark.parametrize('mode', ['exact', 'weak-list', 'any'])
def test_conditional_get_still_checks_approval(media_client, mode):
    client, row, _ = media_client
    etag = f'"{row["content_hash"]}"'
    value = {'exact': etag, 'weak-list': '"other", W/' + etag, 'any': '*'}[mode]
    response = client.get('/api/media/' + row['image_id'], headers={'If-None-Match': value})
    assert response.status_code == 304
    assert response.content == b''
    row['review_status'] = 'rejected'
    assert client.get('/api/media/' + row['image_id'], headers={'If-None-Match': value}).status_code == 404


def test_openapi_declares_raster_response(media_client):
    client, _, _ = media_client
    response = client.get('/openapi.json').json()['paths']['/api/media/{image_id}']['get']
    assert set(response['responses']['200']['content']) == {'image/jpeg', 'image/png', 'image/webp'}


def test_unresolvable_image_path_is_404(media_client, monkeypatch):
    from pathlib import Path
    client, row, _ = media_client
    resolve = Path.resolve
    def unresolved(path, *args, **kwargs):
        if path.name.endswith('.png'):
            raise RuntimeError('Symlink loop')
        return resolve(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'resolve', unresolved)
    assert client.get('/api/media/' + row['image_id']).status_code == 404
