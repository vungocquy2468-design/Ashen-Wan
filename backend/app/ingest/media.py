"""Offline, reviewed entity images; never imported by the chat request path."""
import csv
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from ipaddress import ip_address
import os
from pathlib import Path
import re
import socket
from tempfile import NamedTemporaryFile
from urllib.parse import urljoin, urlsplit
import warnings

import httpx
from PIL import Image, UnidentifiedImageError

PAGE_HOST = 'darksouls3.wikidot.com'
IMAGE_HOST = 'darksouls3.wdfiles.com'
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_HTML_BYTES = 2 * 1024 * 1024
MAX_DIMENSION = 8192
MAX_PIXELS = 25_000_000
FORMATS = {'JPEG': ('jpg', 'image/jpeg'), 'PNG': ('png', 'image/png'), 'WEBP': ('webp', 'image/webp')}
FIELDS = ('image_id', 'table_name', 'entity_id', 'source_page_url', 'original_image_url', 'local_path',
          'kind', 'caption', 'credit', 'rights_note', 'content_hash', 'mime_type', 'byte_size',
          'width', 'height', 'review_status')
type Record = dict[str, str]


def validate_url(url: str, host: str, *, resolve: bool = False) -> str:
    """Only fixed source hosts; validate DNS again before each outgoing request."""
    parts = urlsplit(url)
    if (parts.scheme != 'https' or parts.hostname != host or parts.username is not None
            or parts.password is not None or parts.port not in (None, 443)
            or parts.fragment or any(ord(char) <= 32 for char in url)):
        raise ValueError('Disallowed media URL')
    if resolve:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        if not addresses or any(not ip_address(address[4][0]).is_global for address in addresses):
            raise ValueError('Disallowed destination address')
        return addresses[0][4][0]
    return ''


def fetch(client: httpx.Client, url: str, host: str, limit: int) -> bytes:
    for redirect in range(4):
        address = validate_url(url, host, resolve=True)
        # Pin the checked IP while keeping certificate verification against the source host.
        destination = httpx.URL(url).copy_with(host=address)
        with client.stream('GET', destination, headers={'Host': host}, extensions={'sni_hostname': host},
                           follow_redirects=False, timeout=20) as response:
            if response.status_code in (301, 302, 303, 307, 308):
                if redirect == 3 or not response.headers.get('location'):
                    raise ValueError('Too many or invalid redirects')
                url = urljoin(url, response.headers['location'])
                parts = urlsplit(url)
                if host == PAGE_HOST and parts.scheme == 'http' and parts.netloc == PAGE_HOST:
                    # Legacy Wikidot page redirects can advertise HTTP; the actual next request remains HTTPS.
                    url = parts._replace(scheme='https').geturl()
                continue
            response.raise_for_status()
            if response.status_code != 200:
                raise ValueError('Expected a complete HTTP 200 response')
            declared = response.headers.get('content-length')
            if declared is not None and int(declared) > limit:
                raise ValueError('Response size exceeds limit')
            body = bytearray()
            for chunk in response.iter_bytes(chunk_size=64 * 1024):
                body.extend(chunk)
                if len(body) > limit:
                    raise ValueError('Response size exceeds limit')
            return bytes(body)
    raise ValueError('Too many redirects')


class _MainImages(HTMLParser):
    def __init__(self, page_url: str, armor_sets: bool = False, entity: Record | None = None):
        super().__init__()
        self.page_url = page_url
        self.depth = 0
        self.images: list[Record] = []
        self.armor_sets = armor_sets
        self.set_table = 0
        self.master_span = 0
        self.table = (entity or {}).get('table_name', '')
        self.name = (entity or {}).get('entity_name', '')
        self.parents: list[tuple[str, list[str]]] = []
        self.ending_rows: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == 'div':
            if self.depth:
                self.depth += 1
            elif attributes.get('id') == 'page-content':
                self.depth = 1
        classes = (attributes.get('class') or '').split()
        if tag not in {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}:
            self.parents.append((tag, classes))
        within = lambda name: any(name in parent_classes for _, parent_classes in self.parents)
        if self.depth and self.armor_sets:
            if tag == 'table' and (self.set_table or 'armorset-image-table' in classes):
                self.set_table += 1
            if tag == 'span' and self.set_table and (self.master_span or 'master-image' in classes):
                self.master_span += 1
        source = attributes.get('src') or ''
        set_image = (self.set_table and self.master_span
                     and source.startswith(f'https://{IMAGE_HOST}/local--files/image-set-armor-sets:'))
        path = urlsplit(urljoin(self.page_url, source)).path
        page_slug = urlsplit(self.page_url).path.strip('/')
        if self.table == 'endings' and self.depth:
            if tag == 'tr':
                self.ending_rows.append({'label': [], 'active': False, 'complete': False, 'images': []})
            elif self.ending_rows:
                row = self.ending_rows[-1]
                if tag == 'strong' and not row['complete']:
                    row['active'] = True
                if tag == 'img' and path.startswith('/local--files/trophies/'):
                    row['images'].append((source, attributes))
        covenant_icon = path.startswith('/local--files/image-sets:covenant-icons/')
        scoped = ((self.table == 'objects' and within('flex-infobox') and within('master-image'))
                  or (self.table == 'covenants' and covenant_icon and within('covenant-infobox') and 'master-image' in classes)
                  or (self.table == 'covenant_ranks' and covenant_icon and within('image-infobox')
                      and 'master-image' in classes and attributes.get('title') in {self.name, self.name + ' Icon'})
                  or (self.table == 'character_stats' and path.startswith('/local--files/image-sets:menu-icons/')
                      and any(parent == 'table' for parent, _ in self.parents)
                      and (attributes.get('title') in {self.name, self.name + ' Icon'}
                           or (self.name.casefold() == page_slug.casefold() and path.rsplit('/', 1)[-1] == page_slug + '.png'))))
        # Site markers narrow candidates; neither path grants approval.
        if tag == 'img' and self.depth and ('main-image' in classes or set_image or scoped):
            if source := attributes.get('src'):
                self._add(source, attributes)
        if tag == 'a' and self.depth and self.table == 'locations' and within('flex-left') and 'with-lb' in classes:
            original = attributes.get('href') or ''
            if urlsplit(urljoin(self.page_url, original)).path.startswith(('/local--files/image-set:areas/', '/local--files/areas/')):
                self._add(original, attributes)

    def _add(self, source: str, attributes: dict[str, str | None]) -> None:
        url = urljoin(self.page_url, source)
        parts = urlsplit(url)
        # Only the existing first-party file alias may become an HTTPS CDN URL.
        if (parts.scheme in ('http', 'https') and parts.netloc in (PAGE_HOST, IMAGE_HOST)
                and parts.path.startswith('/local--files/')):
            url = parts._replace(scheme='https', netloc=IMAGE_HOST).geturl()
        validate_url(url, IMAGE_HOST)
        candidate = {'url': url, 'title': attributes.get('title') or '', 'alt': attributes.get('alt') or ''}
        if candidate not in self.images:
            self.images.append(candidate)

    def handle_endtag(self, tag: str) -> None:
        if self.ending_rows:
            if tag == 'strong':
                self.ending_rows[-1].update(active=False, complete=True)
            if tag == 'tr':
                row = self.ending_rows.pop()
                if ' '.join(''.join(row['label']).split()) == self.name:
                    for source, attributes in row['images']:
                        self._add(source, attributes)
        for index in range(len(self.parents) - 1, -1, -1):
            if self.parents[index][0] == tag:
                del self.parents[index:]
                break
        if tag == 'span' and self.master_span:
            self.master_span -= 1
        if tag == 'table' and self.set_table:
            self.set_table -= 1
        if tag == 'div' and self.depth:
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.ending_rows and self.ending_rows[-1]['active']:
            self.ending_rows[-1]['label'].append(data)


def load_entity(dataset: Path, table: str, entity_id: str) -> Record:
    with (dataset / 'rag_entities.csv').open(encoding='utf-8-sig', newline='') as stream:
        matches = [row for row in csv.DictReader(stream)
                   if row['table_name'] == table and row['entity_id'] == entity_id]
    if len(matches) != 1:
        raise ValueError('Expected one entity in the dataset')
    entity = matches[0]
    if (entity['canonical_table'], entity['canonical_entity_id']) != (table, entity_id):
        raise ValueError('Collect images against the canonical entity, not a view')
    validate_url(entity['source_url'], PAGE_HOST)
    return entity


def image_candidates(client: httpx.Client, entity: Record) -> list[Record]:
    parser = _MainImages(entity['source_url'], armor_sets=entity['table_name'] == 'armor_sets', entity=entity)
    parser.feed(fetch(client, entity['source_url'], PAGE_HOST, MAX_HTML_BYTES).decode('utf-8'))
    parser.close()
    return parser.images


def image_metadata(payload: bytes) -> Record:
    if not payload or len(payload) > MAX_IMAGE_BYTES:
        raise ValueError('Image size exceeds limit or is empty')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(payload), formats=list(FORMATS)) as image:
                width, height = image.size
                if not (0 < width <= MAX_DIMENSION and 0 < height <= MAX_DIMENSION and width * height <= MAX_PIXELS):
                    raise ValueError('Image dimensions exceed limit')
                extension, mime = FORMATS[image.format]
                image.verify()
            # verify() alone does not decode every pixel of JPEG/WebP files.
            with Image.open(BytesIO(payload), formats=list(FORMATS)) as image:
                image.load()
    except (OSError, SyntaxError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ValueError('Invalid or unsupported image') from error
    return {'content_hash': sha256(payload).hexdigest(), 'mime_type': mime, 'byte_size': str(len(payload)),
            'width': str(width), 'height': str(height), 'extension': extension}


def _path(root: Path, relative: str) -> Path:
    path = root / relative
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('Unsafe media path')
    return path


def read_manifest(root: Path) -> list[Record]:
    path = _path(root, 'entity_images.csv')
    if not path.exists():
        return []
    if path.stat().st_size > MAX_IMAGE_BYTES:
        raise ValueError('Manifest size exceeds limit')
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(FIELDS):
            raise ValueError('Invalid manifest header')
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError('Invalid manifest columns')
    if len({row['image_id'] for row in rows}) != len(rows):
        raise ValueError('Duplicate image_id in manifest')
    return rows


def _write_manifest(root: Path, rows: list[Record]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    destination = _path(root, 'entity_images.csv')
    with NamedTemporaryFile(mode='w', encoding='utf-8-sig', newline='', dir=root, delete=False) as stream:
        temporary = Path(stream.name)
        writer = csv.DictWriter(stream, fieldnames=FIELDS, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda row: row['image_id']))
    try:
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def _identifier(row: Record) -> str:
    return sha256('\n'.join(row[key] for key in ('table_name', 'entity_id', 'kind', 'content_hash')).encode()).hexdigest()


def _caption(caption: str) -> str:
    caption = caption.strip()
    if not caption or len(caption) > 300 or any(char in caption for char in '\r\n\x00'):
        raise ValueError('Invalid caption')
    return caption


def collect_image(client: httpx.Client, entity: Record, root: Path, image_url: str, caption: str) -> Record:
    caption = _caption(caption)
    if image_url not in {candidate['url'] for candidate in image_candidates(client, entity)}:
        raise ValueError('Image URL is not a main-image candidate on the source page')
    return _collect_candidate(client, entity, root, image_url, caption)


def collect_entity_images(client: httpx.Client, entity: Record, root: Path, caption: str) -> tuple[list[Record], list[Record]]:
    caption = _caption(caption)
    candidates = image_candidates(client, entity)
    # Discovery and download share this verified candidate set; never trust a caller-supplied list.
    urls = dict.fromkeys(candidate['url'] for candidate in candidates)
    rows = [_collect_candidate(client, entity, root, url, caption, duplicate_url=True) for url in urls] if len(candidates) <= 8 else []
    return candidates, list({row['image_id']: row for row in rows}.values())


def _collect_candidate(client: httpx.Client, entity: Record, root: Path, image_url: str, caption: str, *, duplicate_url: bool = False) -> Record:
    payload = fetch(client, image_url, IMAGE_HOST, MAX_IMAGE_BYTES)
    info = image_metadata(payload)
    row = {'table_name': entity['table_name'], 'entity_id': entity['entity_id'], 'source_page_url': entity['source_url'],
           'original_image_url': image_url, 'local_path': f"images/{info['content_hash']}.{info['extension']}",
           'kind': 'entity', 'caption': caption, 'credit': '', 'rights_note': '', 'review_status': 'pending',
           **{key: value for key, value in info.items() if key != 'extension'}}
    row['image_id'] = _identifier(row)
    rows = read_manifest(root)
    previous = next((item for item in rows if item['image_id'] == row['image_id']), None)
    if previous:
        mutable = {'credit', 'rights_note', 'review_status'} | ({'original_image_url'} if duplicate_url else set())
        if any(previous[key] != value for key, value in row.items() if key not in mutable):
            raise ValueError('Existing mapping differs; review it before changing metadata')
    folder = _path(root, 'images')
    folder.mkdir(parents=True, exist_ok=True)
    target = _path(root, row['local_path'])
    try:
        with target.open('xb') as stream:
            stream.write(payload)
    except FileExistsError:
        if target.stat().st_size != len(payload) or target.read_bytes() != payload:
            raise ValueError('Existing image hash does not match its file')
    if previous:
        return previous
    _write_manifest(root, [*rows, row])
    return row


def validate_image_record(root: Path, row: Record) -> None:
    if (row['review_status'] not in ('pending', 'approved', 'rejected') or not row['caption'].strip()
            or len(row['caption'].strip()) > 300 or any(char in value for value in row.values() for char in '\r\n\x00')):
        raise ValueError('Invalid image metadata')
    if row['review_status'] == 'approved' and (not row['credit'].strip() or not row['rights_note'].strip()):
        raise ValueError('Review requires credit and rights_note')
    if not re.fullmatch('[0-9a-f]{64}', row['content_hash']) or row['image_id'] != _identifier(row):
        raise ValueError('Invalid image identity/hash')
    if not re.fullmatch(r'images/[0-9a-f]{64}\.(jpg|png|webp)', row['local_path']):
        raise ValueError('Unsafe media path')
    target = _path(root, row['local_path'])
    if target.stat().st_size > MAX_IMAGE_BYTES:
        raise ValueError('Image size exceeds limit')
    payload = target.read_bytes()
    if sha256(payload).hexdigest() != row['content_hash']:
        raise ValueError('Image hash changed since collection')
    info = image_metadata(payload)
    if any(row[key] != value for key, value in info.items() if key != 'extension'):
        raise ValueError('Image metadata does not match file')
    if row['local_path'] != f"images/{info['content_hash']}.{info['extension']}" or row['kind'] != 'entity':
        raise ValueError('Image path/kind does not match file')
    validate_url(row['source_page_url'], PAGE_HOST)
    validate_url(row['original_image_url'], IMAGE_HOST)


def approve_image(root: Path, image_id: str, credit: str, rights_note: str, *, entity: Record) -> Record:
    return review_images(root, {image_id: 'approved'}, credit, rights_note, entities=[entity])[0]


def review_images(root: Path, decisions: dict[str, str], credit: str, rights_note: str, *, entities: list[Record]) -> list[Record]:
    """Apply an explicit, visually reviewed ID list atomically; never discover or auto-approve here."""
    if not credit.strip() or not rights_note.strip() or any(char in credit + rights_note for char in '\r\n\x00'):
        raise ValueError('Review requires credit and rights_note')
    if not decisions or set(decisions.values()) - {'approved', 'rejected'}:
        raise ValueError('Review requires explicit approved/rejected decisions')
    rows = read_manifest(root)
    if set(decisions) - {row['image_id'] for row in rows}:
        raise ValueError('Unknown image_id')
    owners = {(entity['table_name'], entity['entity_id']): entity for entity in entities}
    reviewed = []
    for row in rows:
        if row['image_id'] not in decisions:
            continue
        owner = owners.get((row['table_name'], row['entity_id']))
        if owner is None or owner['source_url'] != row['source_page_url']:
            raise ValueError('Manifest source differs from the dataset')
        candidate = {**row, 'review_status': decisions[row['image_id']], 'credit': credit.strip(), 'rights_note': rights_note.strip()}
        validate_image_record(root, candidate)
        row.update(candidate)
        reviewed.append(row)
    _write_manifest(root, rows)
    return reviewed
