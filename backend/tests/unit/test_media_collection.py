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


@pytest.mark.parametrize('table,name,markup,expected', [
    ('locations', 'Anor Londo', '<div class="flex-left"><div class="gallery-box"><a class="with-lb" href="https://darksouls3.wdfiles.com/local--files/image-set:areas/anor.jpg"><img src="https://darksouls3.wdfiles.com/local--resized-images/anor/thumbnail.jpg"></a></div></div>', 'image-set:areas/anor.jpg'),
    ('locations', 'The Dreg Heap', '<div class="flex-left"><a class="with-lb" href="http://darksouls3.wdfiles.com/local--files/areas/the_dreg_heap.JPG"><img src="http://darksouls3.wdfiles.com/local--files/areas/the_dreg_heap.JPG"></a></div>', 'areas/the_dreg_heap.JPG'),
    ('objects', 'Altar', '<div class="flex-infobox"><span class="master-image"><a><img src="http://darksouls3.wdfiles.com/local--files/image-set-npc/altar.png"></a></span></div>', 'image-set-npc/altar.png'),
    ('covenants', 'Aldrich Faithful', '<table class="covenant-infobox"><tr><td class="master-image-cell"><img class="master-image" src="https://darksouls3.wdfiles.com/local--files/image-sets:covenant-icons/aldrich.png"></td></tr></table>', 'image-sets:covenant-icons/aldrich.png'),
    ('covenant_ranks', 'Aldrich Faithful', '<div class="image-infobox"><img class="master-image" title="Aldrich Faithful" src="https://darksouls3.wdfiles.com/local--files/image-sets:covenant-icons/aldrich.png"></div><div class="image-infobox"><img class="master-image" title="Other" src="https://darksouls3.wdfiles.com/local--files/image-sets:covenant-icons/other.png"></div>', 'image-sets:covenant-icons/aldrich.png'),
    ('character_stats', 'Attunement', '<table><tr><td><img title="Attunement Icon" src="https://darksouls3.wdfiles.com/local--files/image-sets:menu-icons/attunement.png"></td></tr></table>', 'image-sets:menu-icons/attunement.png'),
])
def test_scoped_layouts_only_offer_images_for_their_entity_group(table, name, markup, expected):
    html = '<div id="page-content">' + markup + '</div>' + markup
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=html))) as client:
        found = media.image_candidates(client, {**ENTITY, 'table_name': table, 'entity_name': name})
        assert [row['url'] for row in found] == [f'https://{media.IMAGE_HOST}/local--files/{expected}']
        assert media.image_candidates(client, ENTITY) == []


def test_location_ignores_gallery_outside_primary_infobox_and_non_area_files():
    html = '''<div id="page-content"><a class="with-lb" href="https://darksouls3.wdfiles.com/local--files/image-set:areas/other.jpg"></a>
    <div class="flex-left"><a class="with-lb" href="https://darksouls3.wdfiles.com/local--files/menu/icon.png"></a></div></div>'''
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=html))) as client:
        assert media.image_candidates(client, {**ENTITY, 'table_name': 'locations'}) == []


def test_stat_modifier_does_not_receive_the_stat_page_icon():
    html = '<div id="page-content"><img title="Dexterity Icon" src="https://darksouls3.wdfiles.com/local--files/image-sets:menu-icons/dexterity.png"></div>'
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=html))) as client:
        assert media.image_candidates(client, {**ENTITY, 'table_name': 'stat_modifiers', 'entity_name': 'Carthus Milkring'}) == []


def test_stat_icon_can_use_consistent_page_and_file_identity_when_title_is_mistyped():
    html = '<div id="page-content"><table><tr><td><img title="Attunement Icon" src="https://darksouls3.wdfiles.com/local--files/image-sets:menu-icons/endurance.png"></td></tr></table></div>'
    entity = {**ENTITY, 'table_name': 'character_stats', 'entity_name': 'Endurance', 'source_url': 'https://darksouls3.wikidot.com/endurance'}
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=html))) as client:
        assert len(media.image_candidates(client, entity)) == 1
        assert media.image_candidates(client, {**entity, 'entity_name': 'Other Stat'}) == []


def test_scoped_gallery_does_not_bypass_source_host_validation():
    html = '<div id="page-content"><div class="flex-left"><a class="with-lb" href="https://evil.test/local--files/image-set:areas/anor.jpg"></a></div></div>'
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=html))) as client:
        with pytest.raises(ValueError, match='Disallowed'):
            media.image_candidates(client, {**ENTITY, 'table_name': 'locations'})


def test_ending_uses_only_the_exact_named_row_on_the_source_page():
    html = '''<div id="page-content"><table><tr><td><img src="http://darksouls3.wdfiles.com/local--files/trophies/end.jpg"></td>
    <td><strong>The End of Fire</strong></td></tr><tr><td><img src="https://darksouls3.wdfiles.com/local--files/trophies/other.jpg"></td>
    <td><strong>The Usurpation of Fire</strong></td></tr></table></div>'''
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=html))) as client:
        found = media.image_candidates(client, {**ENTITY, 'table_name': 'endings', 'entity_name': 'The End of Fire'})
    assert [row['url'] for row in found] == ['https://darksouls3.wdfiles.com/local--files/trophies/end.jpg']


def test_ending_does_not_select_another_ending_when_its_row_is_missing():
    html = '<div id="page-content"><table><tr><td><img src="https://darksouls3.wdfiles.com/local--files/trophies/end.jpg"></td><td><strong>Other Ending</strong></td></tr></table></div>'
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=html))) as client:
        assert media.image_candidates(client, {**ENTITY, 'table_name': 'endings', 'entity_name': 'The End of Fire'}) == []


def test_legacy_page_redirect_is_upgraded_without_sending_plain_http():
    requests = []
    def handle(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(301, headers={'location': 'http://darksouls3.wikidot.com/enemygroup:cathedral-evangelist'})
        return httpx.Response(200, content=b'page')
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        assert media.fetch(client, PAGE, media.PAGE_HOST, 100) == b'page'
    assert [request.url.scheme for request in requests] == ['https', 'https']
    assert requests[-1].url.path == '/enemygroup:cathedral-evangelist'


@pytest.mark.parametrize('target', ['http://user@darksouls3.wikidot.com/x', 'http://darksouls3.wikidot.com:8080/x',
                                  'http://darksouls3.wikidot.com.evil.test/x', 'http://darksouls3.wikidot.com/x#secret'])
def test_page_redirect_upgrade_keeps_all_url_boundaries(target):
    requests = []
    def handle(request):
        requests.append(request)
        return httpx.Response(301, headers={'location': target})
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(ValueError, match='Disallowed'):
            media.fetch(client, PAGE, media.PAGE_HOST, 100)
    assert len(requests) == 1


def test_collect_entity_reads_source_once_and_never_approves(tmp_path):
    requests = []
    def handle(request):
        requests.append(request.headers['host'])
        return httpx.Response(200, text=HTML) if request.headers['host'] == media.PAGE_HOST else httpx.Response(200, content=picture())
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        candidates, rows = media.collect_entity_images(client, ENTITY, tmp_path, 'Ảnh nhận diện Estus Shard')
    assert len(candidates) == len(rows) == 1
    assert requests == [media.PAGE_HOST, media.IMAGE_HOST]
    assert rows[0]['review_status'] == 'pending'


def test_legacy_first_party_file_alias_uses_https_cdn_only():
    html = '<div id="page-content"><img class="main-image" src="http://darksouls3.wikidot.com/local--files/example/a%20b.png"></div>'
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=html))) as client:
        assert media.image_candidates(client, ENTITY)[0]['url'] == 'https://darksouls3.wdfiles.com/local--files/example/a%20b.png'


@pytest.mark.parametrize('url', [
    'http://user@darksouls3.wikidot.com/local--files/example/a.png',
    'http://darksouls3.wikidot.com:8080/local--files/example/a.png',
    'http://darksouls3.wikidot.com.evil.test/local--files/example/a.png',
    'http://darksouls3.wikidot.com/local--files/example/a.png#fragment',
])
def test_legacy_alias_does_not_relax_url_boundaries(url):
    html = f'<div id="page-content"><img class="main-image" src="{url}"></div>'
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=html))) as client:
        with pytest.raises(ValueError, match='Disallowed'):
            media.image_candidates(client, ENTITY)


def test_duplicate_content_candidates_keep_first_provenance(tmp_path):
    other = 'https://darksouls3.wdfiles.com/duplicate.jpg'
    html = HTML.replace('</td>', f'<img class="main-image" src="{other}"></td>')
    def handle(request):
        return httpx.Response(200, text=html) if request.headers['host'] == media.PAGE_HOST else httpx.Response(200, content=picture())
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        candidates, rows = media.collect_entity_images(client, ENTITY, tmp_path, 'Ảnh nhận diện Estus Shard')
    assert len(candidates) == 2 and len(rows) == 1
    assert rows[0]['original_image_url'] == IMAGE
    assert len(media.read_manifest(tmp_path)) == 1


def test_armor_set_candidates_are_scoped_to_its_source_table():
    front = 'https://darksouls3.wdfiles.com/local--files/image-set-armor-sets:front/front.jpg'
    back = 'https://darksouls3.wdfiles.com/local--files/image-set-armor-sets:back/back.jpg'
    html = f'''<div id="page-content"><table class="armorset-image-table"><tr><td>
      <span class="master-image"><img class="image" src="{front}"></span></td>
      <td><span class="master-image"><img class="image" src="{back}"></span></td>
      <td><span class="master-image"><img src="https://darksouls3.wdfiles.com/local--resized-images/broken/medium.jpg"></span></td>
      </tr></table><span class="master-image"><img src="{IMAGE}"></span></div>'''
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=html))) as client:
        assert [row['url'] for row in media.image_candidates(client, {**ENTITY, 'table_name': 'armor_sets'})] == [front, back]
        assert media.image_candidates(client, ENTITY) == []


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
