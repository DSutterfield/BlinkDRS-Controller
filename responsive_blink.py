"""Controller Cloud adapter: validated v4 listing and atomic archive downloads."""
import asyncio
import hashlib
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import aiofiles
from blinkpy.blinkpy import Blink
from cloud_media import MediaIndex, digest, install_compat, list_clips

log = logging.getLogger(__name__)
install_compat()

class ResponsiveBlink(Blink):
    def __init__(self, *args, **kwargs):
        self._controller_cloud_v4 = True
        self._cloud_metadata_cache = None
        super().__init__(*args, **kwargs)

    async def get_videos_metadata(self, since=None, camera='all', stop=10):
        from dateutil.parser import parse
        if since is None:
            since = datetime.fromtimestamp(self.last_refresh, timezone.utc).isoformat()
        elif isinstance(since, str):
            parsed = parse(since)
            since = parsed.replace(tzinfo=timezone.utc).isoformat() if parsed.tzinfo is None else parsed.isoformat()
        key = (since, stop)
        cached = self._cloud_metadata_cache
        if cached and cached[0] == key and time.monotonic() - cached[1] < 10:
            return cached[2]
        events = await list_clips(self, since, stop)
        self._cloud_metadata_cache = (key, time.monotonic(), events)
        return events

    async def _parse_downloaded_items(self, result, camera, path, delay, debug,
                                      filename_format=None):
        from archive_io import archive_io
        from metadata_helper import event_to_sidecar
        formatter = filename_format or self._format_filename_default
        folder = Path(path).resolve(); archive = folder.parent
        if folder.name != 'clips':
            raise ValueError('Cloud downloads require the archive clips directory')
        index = await archive_io(MediaIndex, archive)
        catalog_paths = await archive_io(index.catalog_paths)
        self._cloud_catalog_candidates = set()
        staging = archive / '.cloud-downloads'; staging.mkdir(exist_ok=True)
        for event in result:
            if event.get('deleted') or (event['device_name'] not in camera and 'all' not in camera):
                continue
            if debug:
                log.info('Cloud clip available: %s %s', event['device_name'], event['created_at'])
                continue
            existing = await archive_io(index.lookup, event)
            if existing is not None:
                if existing and str(existing.relative_to(archive)) not in catalog_paths:
                    self._cloud_catalog_candidates.add(existing)
                continue
            target = Path(formatter(event['created_at'], event['device_name'], str(folder))).resolve()
            if target.parent != folder:
                raise ValueError('Cloud download escaped the archive directory')
            partial = staging / (uuid.uuid4().hex + '.partial')
            response = await self.do_http_get(event['media'])
            try:
                if response is None or response.status != 200:
                    raise RuntimeError('Blink did not return a complete recording')
                expected = response.content_length
                count = 0; sha = hashlib.sha256(); head = b''
                async with aiofiles.open(partial, 'xb') as f:
                    async for chunk in response.content.iter_chunked(262144):
                        count += len(chunk)
                        if count > 256 * 1024 * 1024:
                            raise ValueError('Cloud recording exceeded the download size limit')
                        if len(head) < 32:
                            head += chunk[:32-len(head)]
                        sha.update(chunk); await f.write(chunk)
                if not count or (expected is not None and expected != count) or b'ftyp' not in head:
                    raise ValueError('Blink returned an incomplete or invalid MP4')
            finally:
                if response is not None:
                    response.release()
            value = sha.hexdigest()
            canonical = await archive_io(index.legacy_match, event, count, value)
            if canonical is not None:
                await archive_io(index.remember, event, canonical, value)
                partial.unlink()
                log.info('Linked Cloud recording to its unchanged archived bytes: %s', canonical.name)
                continue
            if target.exists():
                if await archive_io(digest, target) != value:
                    raise ValueError('Cloud filename collision; existing recording preserved')
                side = json.loads(target.with_suffix('.json').read_text())
                if side.get('cloud_api') != 4 or str(side.get('id')) != str(event['id']):
                    raise ValueError('Existing recording has different provenance; preserved')
                partial.unlink()
            else:
                side = event_to_sidecar(event); side['video_sha256'] = value
                side_path = target.with_suffix('.json'); temp = side_path.with_suffix('.json.partial')
                if side_path.exists():
                    prior = json.loads(side_path.read_text())
                    if prior.get('cloud_api') != 4 or str(prior.get('id')) != str(event['id']):
                        raise ValueError('Existing sidecar has different provenance; preserved')
                await archive_io(temp.write_text, json.dumps(side, indent=2))
                os.replace(temp, side_path); os.replace(partial, target)
                log.info('Downloaded video to %s', target)
            if str(target.relative_to(archive)) not in catalog_paths:
                self._cloud_catalog_candidates.add(target)
            await archive_io(index.remember, event, target, value)
            if delay > 0:
                await asyncio.sleep(delay)
