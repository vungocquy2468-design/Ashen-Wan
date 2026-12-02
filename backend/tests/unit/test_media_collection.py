import csv
from hashlib import sha256
from io import BytesIO
import os
import json
from pathlib import Path
import subprocess
import sys

import httpx
from PIL import Image
import pytest

from app.ingest import media

PAGE = 'https://darksouls3.wikidot.com/tool:estus-shard'
IMAGE = 'https://darksouls3.wdfiles.com/local--files/image-set:tools/estus-shard-dish.jpg'
ENTITY = {'table_name': 'items', 'entity_id': 'a' * 64, 'entity_name': 'Estus Shard',
          'canonical_table': 'items', 'canonical_entity_id': 'a' * 64, 'source_url': PAGE}
HTML = f'''<img class="main-image" src="https://example.com/outside.png">
<div id="page-content"><table><tr><td>
<img class="menu-icon" src="https://darksouls3.wdfiles.com/icon.png">
<img class="main-image" src="{IMAGE}" title="Estus Shard" alt="${{name}} Image">
</td></tr></table></div><img class="main-image" src="https://example.com/footer.png">'''


@pytest.fixture(autouse=True)
def public_dns(monkeypatch):
    monkeypatch.setattr(media.socket, 'getaddrinfo', lambda *args, **kwargs: [(2, 1, 6, '', ('1.1.1.1', 443))])


def picture(fmt='JPEG', size=(32, 24)):
    output = BytesIO()
    Image.new('RGB', size, 'gold').save(output, format=fmt)
    return output.getvalue()


def client_for(payload=None):
    def handle(request):
        original = str(request.url.copy_with(host=request.headers['host']))
        if original == PAGE:
            return httpx.Response(200, text=HTML)
        assert original == IMAGE
        # File decoding, not Content-Type, determines the accepted format.
        return httpx.Response(200, content=payload or picture(), headers={'content-type': 'application/octet-stream'})
    return httpx.Client(transport=httpx.MockTransport(handle))


def test_candidate_is_main_image_inside_page_content_only():
    with client_for() as client:
        candidates = media.image_candidates(client, ENTITY)
    assert candidates == [{'url': IMAGE, 'title': 'Estus Shard', 'alt': '${name} Image'}]


@pytest.mark.parametrize('url', [
    'http://darksouls3.wikidot.com/tool:estus-shard',
    'https://darksouls3.wikidot.com.evil.test/x',
    'https://user:password@darksouls3.wikidot.com/x',
    'https://darksouls3.wikidot.com:8443/x',
    'https://127.0.0.1/x',
    'file:///etc/passwd',
])
def test_unsafe_url_never_sends_http(url):
    with httpx.Client(transport=httpx.MockTransport(lambda request: pytest.fail('HTTP must not be sent'))) as client:
        with pytest.raises(ValueError):
            media.fetch(client, url, 'darksouls3.wikidot.com', 100)


@pytest.mark.parametrize('address', ['127.0.0.1', '10.0.0.1', '169.254.169.254', '::1', 'fc00::1'])
def test_private_dns_never_sends_http(monkeypatch, address):
    monkeypatch.setattr(media.socket, 'getaddrinfo', lambda *args, **kwargs: [(2, 1, 6, '', (address, 443))])
    with httpx.Client(transport=httpx.MockTransport(lambda request: pytest.fail('HTTP must not be sent'))) as client:
        with pytest.raises(ValueError, match='address'):
            media.fetch(client, PAGE, 'darksouls3.wikidot.com', 100)


def test_redirect_checked_before_next_http():
    calls = []
    def redirect(request):
        calls.append(str(request.url.copy_with(host=request.headers['host'])))
        return httpx.Response(302, headers={'location': 'https://127.0.0.1/private'})
    with httpx.Client(transport=httpx.MockTransport(redirect), follow_redirects=True) as client:
        with pytest.raises(ValueError):
            media.fetch(client, PAGE, 'darksouls3.wikidot.com', 100)
    assert calls == [PAGE]


def test_redirect_loop_stops_after_four_requests():
    calls = []
    def redirect(request):
        calls.append(str(request.url.copy_with(host=request.headers['host'])))
        return httpx.Response(302, headers={'location': PAGE})
    with httpx.Client(transport=httpx.MockTransport(redirect)) as client:
        with pytest.raises(ValueError, match='redirect'):
            media.fetch(client, PAGE, 'darksouls3.wikidot.com', 100)
    assert len(calls) == 4


def test_stream_size_limit_without_content_length():
    class Chunks(httpx.SyncByteStream):
        def __iter__(self):
            yield b'x' * 60
            yield b'x' * 41
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=Chunks()))) as client:
        with pytest.raises(ValueError, match='size'):
            media.fetch(client, PAGE, 'darksouls3.wikidot.com', 100)


@pytest.mark.parametrize('payload', [b'<html>not an image</html>', b'<svg/>', picture('GIF'), picture()[:80]])
def test_rejects_invalid_or_unsupported_image(payload):
    with pytest.raises(ValueError):
        media.image_metadata(payload)


def test_rejects_oversized_dimensions_before_decode(monkeypatch):
    monkeypatch.setattr(media, 'MAX_DIMENSION', 31)
    with pytest.raises(ValueError, match='dimensions'):
        media.image_metadata(picture())


def test_collection_records_real_bytes_and_is_repeatable(tmp_path):
    payload = picture()
    with client_for(payload) as client:
        first = media.collect_image(client, ENTITY, tmp_path, IMAGE, 'Ảnh nhận diện Estus Shard')
        second = media.collect_image(client, ENTITY, tmp_path, IMAGE, 'Ảnh nhận diện Estus Shard')
    digest = sha256(payload).hexdigest()
    assert first == second
    assert first['review_status'] == 'pending'
    assert first['content_hash'] == digest
    assert first['mime_type'] == 'image/jpeg'
    assert (first['width'], first['height'], first['byte_size']) == ('32', '24', str(len(payload)))
    assert (tmp_path / first['local_path']).read_bytes() == payload
    manifest = (tmp_path / 'entity_images.csv').read_bytes()
    assert manifest.startswith(b'\xef\xbb\xbf"image_id"')
    assert len(list(csv.DictReader(manifest.decode('utf-8-sig').splitlines()))) == 1


def test_unlisted_image_cannot_be_downloaded(tmp_path):
    with client_for() as client, pytest.raises(ValueError, match='candidate'):
        media.collect_image(client, ENTITY, tmp_path, IMAGE + '?other', 'Ảnh')
    assert not (tmp_path / 'entity_images.csv').exists()


def test_symlinked_image_folder_does_not_write_outside(tmp_path):
    outside = tmp_path / 'outside'
    outside.mkdir()
    root = tmp_path / 'media'
    root.mkdir()
    try:
        (root / 'images').symlink_to(outside, target_is_directory=True)
    except OSError:
        if os.name != 'nt':
            raise
        import _winapi
        _winapi.CreateJunction(str(outside), str(root / 'images'))
    with client_for() as client, pytest.raises(ValueError, match='path'):
        media.collect_image(client, ENTITY, root, IMAGE, 'Ảnh')
    assert list(outside.iterdir()) == []


def test_review_checks_hash_and_preserves_approval_on_recollection(tmp_path):
    with client_for() as client:
        row = media.collect_image(client, ENTITY, tmp_path, IMAGE, 'Ảnh Estus Shard')
        approved = media.approve_image(tmp_path, row['image_id'], 'Nguồn thử nghiệm', 'Chỉ dùng trong test', entity=ENTITY)
        assert approved['review_status'] == 'approved'
        assert media.collect_image(client, ENTITY, tmp_path, IMAGE, 'Ảnh Estus Shard') == approved
    (tmp_path / row['local_path']).write_bytes(b'changed')
    with pytest.raises(ValueError, match='hash'):
        media.approve_image(tmp_path, row['image_id'], 'Nguồn', 'Ghi chú', entity=ENTITY)


def test_review_requires_credit_and_rights_note(tmp_path):
    with client_for() as client:
        row = media.collect_image(client, ENTITY, tmp_path, IMAGE, 'Ảnh')
    with pytest.raises(ValueError, match='credit'):
        media.approve_image(tmp_path, row['image_id'], '', '', entity=ENTITY)


def test_review_dataset_mismatch_never_marks_approved(tmp_path):
    with client_for() as client:
        row = media.collect_image(client, ENTITY, tmp_path, IMAGE, 'Ảnh')
    before = (tmp_path / 'entity_images.csv').read_bytes()
    with pytest.raises(ValueError, match='dataset'):
        media.approve_image(tmp_path, row['image_id'], 'Nguồn', 'Ghi chú',
                            entity={**ENTITY, 'source_url': PAGE + '-changed'})
    assert (tmp_path / 'entity_images.csv').read_bytes() == before


def test_fetch_pins_validated_address_and_keeps_host_for_tls():
    def handle(request):
        assert request.url.host == '1.1.1.1'
        assert request.headers['host'] == 'darksouls3.wikidot.com'
        assert request.extensions['sni_hostname'] == 'darksouls3.wikidot.com'
        return httpx.Response(200, content=b'ok')
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        assert media.fetch(client, PAGE, 'darksouls3.wikidot.com', 100) == b'ok'


def test_mixed_public_and_private_dns_is_rejected(monkeypatch):
    monkeypatch.setattr(media.socket, 'getaddrinfo', lambda *a, **k: [
        (2, 1, 6, '', ('1.1.1.1', 443)), (2, 1, 6, '', ('10.0.0.1', 443))])
    with httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail('Unsafe DNS sent HTTP'))) as client:
        with pytest.raises(ValueError, match='address'):
            media.fetch(client, PAGE, 'darksouls3.wikidot.com', 100)


@pytest.mark.parametrize('fmt,mime', [('JPEG', 'image/jpeg'), ('PNG', 'image/png'), ('WEBP', 'image/webp')])
def test_decodes_supported_raster_formats(fmt, mime):
    assert media.image_metadata(picture(fmt))['mime_type'] == mime


def test_pixel_count_limit(monkeypatch):
    monkeypatch.setattr(media, 'MAX_PIXELS', 32 * 24 - 1)
    with pytest.raises(ValueError, match='dimensions'):
        media.image_metadata(picture())


def test_corrupted_existing_file_is_not_overwritten(tmp_path):
    with client_for() as client:
        row = media.collect_image(client, ENTITY, tmp_path, IMAGE, 'Ảnh')
        path = tmp_path / row['local_path']
        path.write_bytes(b'changed')
        with pytest.raises(ValueError, match='hash'):
            media.collect_image(client, ENTITY, tmp_path, IMAGE, 'Ảnh')
        assert path.read_bytes() == b'changed'


def test_cli_review_with_unicode_works_on_windows_legacy_stdout(tmp_path):
    dataset = tmp_path / 'dataset'
    dataset.mkdir()
    with (dataset / 'rag_entities.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(ENTITY))
        writer.writeheader()
        writer.writerow(ENTITY)
    root = tmp_path / 'media'
    with client_for() as client:
        row = media.collect_image(client, ENTITY, root, IMAGE, 'Ảnh nhận diện Estus Shard')
    result = subprocess.run([sys.executable, '-m', 'scripts.collect_images', '--data-dir', str(dataset),
                             '--media-dir', str(root), 'approve', '--entity-id', ENTITY['entity_id'],
                             '--image-id', row['image_id'], '--credit', 'Nguồn thử nghiệm',
                             '--rights-note', 'Chỉ dùng trong test'],
                            cwd=Path(__file__).resolve().parents[2],
                            env={**os.environ, 'PYTHONIOENCODING': 'cp1252'}, capture_output=True)
    assert result.returncode == 0, result.stderr.decode('cp1252', errors='replace')
    assert json.loads(result.stdout.decode('ascii'))['caption'] == 'Ảnh nhận diện Estus Shard'
