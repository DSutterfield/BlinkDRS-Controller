"""Blink's current Cloud clip list and explicit, inventory-bound provenance.

No installed BlinkPy files are changed. Imports stay standard-library-only so
the same pinned source can be loaded by CPU helpers without BlinkPy installed.
"""
import asyncio
import hashlib
import json
import logging
import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit

LOG = logging.getLogger(__name__)
MAX_PAGES = 30
MAX_EMPTY_PAGES = 10

def positive(value):
    text = str(value)
    if isinstance(value, bool) or not re.fullmatch(r'[1-9][0-9]*', text):
        raise ValueError('Invalid Cloud identity')
    return text

def utc(value):
    parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('Cloud timestamp has no timezone')
    return parsed.astimezone(timezone.utc)

def media_path(value, account, media, kind, host=None):
    if not isinstance(value, str):
        raise ValueError('Missing Cloud media URL')
    parts = urlsplit(value)
    if parts.scheme or parts.netloc:
        if host is None or parts.scheme != 'https' or parts.netloc != host:
            raise ValueError('Unrecognized Cloud media host')
    identity = route_identity(parts.path)
    if identity['account_id'] != positive(account) or identity['media_id'] != positive(media) or identity['kind'] != kind or parts.fragment:
        raise ValueError('Cloud media identity does not match URL')
    return parts.path + ('?' + parts.query if parts.query else '')

def route_identity(path):
    match = re.fullmatch(r'/api/v4/accounts/([1-9][0-9]*)/media/(EVM-([1-9][0-9]*)-([1-9][0-9]*)-([1-9][0-9]*)-([A-Za-z0-9_]+)-([1-9][0-9]*)-([A-Za-z0-9_]+)-([1-9][0-9]*))/(video|thumbnail)/contents', path)
    if not match:
        raise ValueError('Unrecognized Cloud media route')
    a, token, ring, stamp, device, product, network, source, media, kind = match.groups()
    return dict(account_id=a, token=token, ring_device_id=ring, start_ms=int(stamp),
                device_id=device, device_type=product, network_id=network,
                source=source, media_id=media, kind=kind)

def bind_routes(metadata, device_type):
    video = route_identity(urlsplit(metadata['media']).path)
    thumbnail = route_identity(urlsplit(metadata['thumbnail']).path)
    if video['token'] != thumbnail['token'] or video['account_id'] != thumbnail['account_id']:
        raise ValueError('Cloud video and thumbnail refer to different recordings')
    if (video['device_id'], video['network_id'], video['device_type'], video['source']) != (positive(metadata['device_id']), positive(metadata['network_id']), device_type, metadata['source']):
        raise ValueError('Cloud device identity does not match media route')
    if not 0 <= video['start_ms']/1000 - utc(metadata['created_at']).timestamp() < 1:
        raise ValueError('Cloud capture time does not match media route')
    if metadata.get('ring_device_id') is not None and positive(metadata['ring_device_id']) != video['ring_device_id']:
        raise ValueError('Cloud device alias does not match media route')

def normalize(entry, blink):
    event = dict(entry)
    account = positive(blink.account_id)
    media = positive(event.get('id'))
    device = positive(event.get('device_id'))
    network = positive(event.get('network_id'))
    cameras = [c for c in blink.cameras.values()
               if str(c.camera_id) == device and str(c.network_id) == network]
    if len(cameras) != 1:
        raise ValueError('Cloud camera is not in the authenticated inventory')
    camera = cameras[0]
    if not camera.product_type or event.get('device') != camera.product_type:
        raise ValueError('Cloud device type does not match inventory')
    if not isinstance(event.get('device_name'), str) or not event['device_name'].strip():
        raise ValueError('Cloud recording has no camera name')
    host = urlsplit(blink.urls.base_url).netloc
    event['media'] = media_path(event.get('media'), account, media, 'video', host)
    event['thumbnail'] = media_path(event.get('thumbnail'), account, media, 'thumbnail', host)
    event['created_at'] = utc(event['created_at']).isoformat(timespec='seconds')
    bind_routes(event, camera.product_type)
    if event.get('updated_at'):
        event['updated_at'] = utc(event['updated_at']).isoformat()
    event.update(cloud_api=4, account_id=account, device_id=device,
                 inventory_identity={'account_id': account, 'device_id': device,
                                     'network_id': network, 'device_type': camera.product_type})
    return event

def sidecar_identity(metadata):
    account = positive(metadata.get('account_id'))
    media = positive(metadata.get('id'))
    device = positive(metadata.get('device_id'))
    network = positive(metadata.get('network_id'))
    inventory = metadata.get('inventory_identity')
    expected = dict(account_id=account, device_id=device, network_id=network,
                    device_type=metadata.get('device_type'))
    if inventory != expected or not isinstance(expected['device_type'], str) or not expected['device_type']:
        raise ValueError('Cloud sidecar inventory identity changed')
    media_path(metadata.get('media'), account, media, 'video')
    media_path(metadata.get('thumbnail'), account, media, 'thumbnail')
    bind_routes(metadata, metadata.get('device_type'))
    return dict(blink_system_id=network, system_name=metadata['network_name'],
                blink_device_id=device, device_name=metadata['device_name'],
                device_type=metadata['device_type'])

async def request_page(blink, since, cursor=None):
    from blinkpy import api
    query = {'start_time': utc(since).strftime('%Y-%m-%dT%H:%M:%S+0000')}
    if cursor is not None:
        query['pagination_key'] = cursor
    url = f'{blink.urls.base_url}/api/v4/accounts/{positive(blink.account_id)}/media?{urlencode(query)}'
    response = await api.http_post(blink, url)
    if not isinstance(response, dict) or not isinstance(response.get('media'), list):
        raise RuntimeError('Blink Cloud clip list returned an invalid response')
    return response

async def list_clips(blink, since, stop=10):
    cursor = None
    cursors = set()
    seen = {}
    result = []
    empty = 0
    for _ in range(min(MAX_PAGES, max(1, stop - 1))):
        response = await request_page(blink, since, cursor)
        added = 0
        for entry in response['media']:
            if not isinstance(entry, dict) or not entry.get('media'):
                continue
            event = normalize(entry, blink)
            identity = (event['device_id'], str(event['network_id']), event['created_at'], urlsplit(event['media']).path)
            media_id = str(event['id'])
            if media_id in seen and seen[media_id] != identity:
                raise ValueError('Cloud pagination changed a recording identity')
            if media_id not in seen:
                seen[media_id] = identity; result.append(event); added += 1
        empty = empty + 1 if not added else 0
        nxt = response.get('pagination_key')
        if not nxt:
            return result
        key = json.dumps(nxt, sort_keys=True)
        if key in cursors or nxt == cursor:
            raise RuntimeError('Blink Cloud repeated its pagination cursor')
        if empty >= MAX_EMPTY_PAGES:
            raise RuntimeError('Blink Cloud returned too many empty pages')
        cursors.add(key); cursor = nxt
    raise RuntimeError('Blink Cloud clip list exceeded its page limit')

def digest(path):
    h = hashlib.sha256()
    before = path.stat()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('Recording changed while hashing')
    return h.hexdigest()

def install_compat():
    """Route SDK motion polling for our adapter through v4, without disk edits."""
    from blinkpy import api
    if getattr(api.request_videos, '_controller_cloud_v4', False):
        return
    original = api.request_videos
    async def request_videos(blink, time=None, page=0):
        if not getattr(blink, '_controller_cloud_v4', False):
            return await original(blink, time=time, page=page)
        since = datetime.fromtimestamp(time or 0, timezone.utc).isoformat()
        cursor = None
        for _ in range(max(1, min(MAX_PAGES, page))):
            response = await request_page(blink, since, cursor)
            entries = []
            for raw in response['media']:
                if not isinstance(raw, dict) or not raw.get('media'):
                    continue
                e = dict(raw);host = urlsplit(blink.urls.base_url).netloc
                e['media'] = media_path(e['media'], blink.account_id, e['id'], 'video', host)
                if e.get('thumbnail'):
                    e['thumbnail'] = media_path(e['thumbnail'], blink.account_id, e['id'], 'thumbnail', host)
                entries.append(e)
            cursor = response.get('pagination_key')
            if not cursor:
                break
        return {'media': entries}
    request_videos._controller_cloud_v4 = True
    api.request_videos = request_videos

class MediaIndex:
    """Remote aliases never rewrite canonical catalog IDs or human evidence."""
    def __init__(self, archive):
        self.archive = Path(archive).resolve()
        self.path = self.archive / '.cloud-media.sqlite3'
        with self.connect() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS aliases(
                account_id TEXT, media_id TEXT, video_path TEXT, sha256 TEXT,
                network_id TEXT, device_id TEXT, created_at TEXT,
                PRIMARY KEY(account_id,media_id));
                CREATE TABLE IF NOT EXISTS hashes(video_path TEXT PRIMARY KEY,
                bytes INTEGER,mtime_ns INTEGER,sha256 TEXT);
                CREATE TABLE IF NOT EXISTS state(name TEXT PRIMARY KEY,value TEXT);''')
            c.execute('CREATE UNIQUE INDEX IF NOT EXISTS cloud_alias_asset ON aliases(account_id,video_path)')
    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=5)
        try:
            with connection:
                yield connection
        finally:
            connection.close()
    def begin_since(self, now):
        with self.connect() as c:
            row = c.execute("SELECT value FROM state WHERE name='pending_since'").fetchone()
        if row:
            return row[0]
        start = now.timestamp() - 86400
        db = self.archive / 'blink_catalog.db'
        if db.exists():
            with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True, timeout=5)) as c:
                latest = c.execute("SELECT MAX(julianday(captured_at)) FROM clips WHERE metadata_status='matched' AND blink_media_id IS NOT NULL AND coalesce(source,'')<>'recorded_live'").fetchone()[0]
            if latest is not None:
                start = min(start, (latest - 2440587.5) * 86400 - 180)
        value = datetime.fromtimestamp(start, timezone.utc).isoformat(timespec='seconds')
        with self.connect() as c:
            c.execute("INSERT INTO state VALUES('pending_since',?)", (value,))
        return value
    def complete_poll(self):
        with self.connect() as c:
            c.execute("DELETE FROM state WHERE name='pending_since'")
    def catalog_paths(self):
        db = self.archive / 'blink_catalog.db'
        if not db.exists():
            return set()
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True, timeout=5)) as c:
            return {r[0] for r in c.execute('SELECT video_path FROM clips')}
    def recording(self, relative):
        p = (self.archive / relative).resolve()
        if not p.is_relative_to(self.archive / 'clips'):
            raise ValueError('Cloud alias escaped the recording directory')
        return p
    def fingerprint(self, path):
        # Stat equality is not proof of unchanged bytes. Alias decisions retain
        # full source validation, including same-size/same-mtime tampering.
        return digest(path)
    def lookup(self, event):
        with self.connect() as c:
            row = c.execute('SELECT video_path,sha256,network_id,device_id FROM aliases WHERE account_id=? AND media_id=?',
                            (str(event['account_id']), str(event['id']))).fetchone()
        if row is None:
            return None
        if row[2:] != (str(event['network_id']), str(event['device_id'])):
            raise ValueError('Cloud alias device identity changed')
        path = self.recording(row[0])
        if not path.is_file():
            # Respect catalog deletions; never silently resurrect a deleted clip.
            return False
        if self.fingerprint(path) != row[1]:
            raise ValueError('Canonical recording no longer matches its Cloud alias')
        return path
    def remember(self, event, path, sha):
        relative = str(path.resolve().relative_to(self.archive)); self.recording(relative)
        values = (str(event['account_id']), str(event['id']), relative, sha,
                  str(event['network_id']), str(event['device_id']), event['created_at'])
        with self.connect() as c:
            old = c.execute('SELECT * FROM aliases WHERE account_id=? AND media_id=?', values[:2]).fetchone()
            if old is not None and old != values:
                raise ValueError('Cloud alias provenance changed')
            other = c.execute('SELECT media_id FROM aliases WHERE account_id=? AND video_path=?', (values[0], relative)).fetchone()
            if other is not None and other[0] != values[1]:
                raise ValueError('Different Cloud recordings cannot share a canonical review')
            c.execute('INSERT OR IGNORE INTO aliases VALUES(?,?,?,?,?,?,?)', values)
    def legacy_match(self, event, size, sha):
        db = self.archive / 'blink_catalog.db'
        if not db.exists():
            return None
        start = utc(event['created_at']).timestamp()
        with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True, timeout=5)) as c:
            rows = c.execute('''SELECT c.video_path FROM clips c JOIN devices d ON d.id=c.device_id
                JOIN systems s ON s.id=c.system_id WHERE c.local_present=1 AND c.metadata_status='matched'
                AND c.file_size_bytes=? AND d.blink_device_id=? AND s.blink_system_id=?
                AND julianday(c.captured_at) BETWEEN julianday(?,'unixepoch') AND julianday(?,'unixepoch')''',
                (size, str(event['device_id']), str(event['network_id']), start-10, start+max(120, (event.get('clip_length') or 0)+60))).fetchall()
        matches = []
        for (relative,) in rows:
            path = self.recording(relative)
            if not path.is_file():
                continue
            try:
                side = json.loads(path.with_suffix('.json').read_text())
            except (OSError, ValueError):
                continue
            if side.get('cloud_api') == 4 or not side.get('id'):
                continue
            # Time bounds only select candidates. Bytes AND camera/network must
            # match, and ambiguity never inherits another recording's review.
            if self.fingerprint(path) == sha:
                with self.connect() as c:
                    other = c.execute('SELECT 1 FROM aliases WHERE account_id=? AND video_path=? AND media_id<>?',
                                      (str(event['account_id']), str(path.relative_to(self.archive)), str(event['id']))).fetchone()
                if not other:
                    matches.append(path)
        return matches[0] if len(matches) == 1 else None
    def remote_for(self, path, account):
        relative = str(Path(path).resolve().relative_to(self.archive))
        with self.connect() as c:
            rows = c.execute('SELECT media_id,created_at,sha256 FROM aliases WHERE account_id=? AND video_path=?', (str(account), relative)).fetchall()
        if len(rows) > 1:
            raise ValueError('Recording has ambiguous Cloud aliases')
        if rows and digest(self.recording(relative)) != rows[0][2]:
            raise ValueError('Recording changed before Cloud deletion')
        return rows[0][:2] if rows else None

async def confirm_deleted(blink, media_id, created_at):
    """A successful legacy mutation response alone cannot discard a v4 file."""
    since = datetime.fromtimestamp(utc(created_at).timestamp()-2, timezone.utc).isoformat()
    cursor = None;seen = set()
    for _ in range(MAX_PAGES):
        page = await request_page(blink, since, cursor)
        for event in page['media']:
            if str(event.get('id')) == str(media_id):
                return event.get('deleted') is True
        cursor = page.get('pagination_key')
        if not cursor:
            return True
        key = json.dumps(cursor, sort_keys=True)
        if key in seen:
            return False
        seen.add(key)
    return False
