"""Pi-owned live recording, atomic publication, and durable system settings."""
from collections import deque
import asyncio
import contextlib
import json
import math
import logging
import os
from pathlib import Path
import shutil
import sqlite3
import time
from datetime import datetime, timezone
import uuid
from catalog_store import upsert_system, upsert_device
from recording_input import RecordingInput


def recording_warning(reason, delivery, media, wall_difference):
    parts = []
    endings = {'delivery_timeout': 'Recording ended after video delivery stopped.',
               'input_error': 'Recording ended because the local video input failed.',
               'recorder_backpressure': 'Recording ended because the recorder could not keep up.',
               'recorder_ended': 'Recording ended before Stop or the safety limit.'}
    if reason in endings:
        parts.append(endings[reason])
    if delivery['gap_count']:
        noun = 'gap' if delivery['gap_count'] == 1 else 'gaps'
        parts.append(f"Video delivery was interrupted ({delivery['gap_count']} {noun}; longest {delivery['max_gap_seconds']:.1f}s).")
    if media['gap_count']:
        noun = 'gap' if media['gap_count'] == 1 else 'gaps'
        parts.append(f"Saved video timing shows {media['gap_count']} {noun}; longest {media['max_gap_seconds']:.1f}s.")
    if wall_difference > 1:
        parts.append(f'Saved media is {wall_difference:.1f}s shorter than the recording interval.')
    return ' '.join(parts)


def media_timing(data):
    video = next(s for s in data['streams'] if s['codec_type'] == 'video')
    pts = sorted(float(p['pts_time']) for p in data.get('packets', [])
                 if p['stream_index'] == video['index'] and 'pts_time' in p
                 and math.isfinite(float(p['pts_time'])))
    gaps = [dict(from_seconds=round(a, 3), to_seconds=round(b, 3),
                 seconds=round(b-a, 3)) for a, b in zip(pts, pts[1:]) if b-a >= .5]
    return dict(first_video_pts=pts[0] if pts else None,
                last_video_pts=pts[-1] if pts else None, video_packets=len(pts),
                gap_count=len(gaps), max_gap_seconds=max((g['seconds'] for g in gaps), default=0),
                gaps=gaps[:128], gap_details_truncated=len(gaps) > 128)


class RecordingSettings:
    def __init__(self, path):
        self.path = Path(path)
        self.limit = 150
        if not self.path.exists():
            self.save(150)
        if self.path.exists():
            self.limit = self.validate(json.loads(self.path.read_text())['max_duration_seconds'])

    @staticmethod
    def validate(value):
        if isinstance(value, bool) or not isinstance(value, int) or not 5 <= value <= 1800:
            raise ValueError('Recording limit must be a whole number from 5 to 1800 seconds.')
        return value

    def save(self, value):
        value = self.validate(value)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix('.tmp')
        with temp.open('w', encoding='utf-8') as f:
            json.dump({'max_duration_seconds': value}, f)
            f.flush(); os.fsync(f.fileno())
        temp.replace(self.path)
        self.limit = value


def catalog_recording(db, root, path, meta):
    """Idempotent local-only insertion; never create a Blink media identifier."""
    root, path = Path(root), Path(path)
    identity = meta['identity']
    with contextlib.closing(sqlite3.connect(db, timeout=15)) as conn, conn:
        conn.execute('PRAGMA foreign_keys=ON')
        system = upsert_system(conn, identity, meta['created_at'])
        device = upsert_device(conn, identity, system, meta['created_at'])
        thumb = root/'clip_thumbs'/f'{path.stem}.jpg'
        # Existing watched state is intentionally preserved during recovery.
        conn.execute('''INSERT INTO clips
            (metadata_status,device_id,system_id,device_name_snapshot,system_name_snapshot,
             filename,video_path,sidecar_path,thumbnail_path,file_size_bytes,captured_at,
             watched,source,media_type,trigger_type,duration_ms,local_present,cloud_present)
            VALUES ('local_only',?,?,?,?,?,?,?,?,?,?,?,'recorded_live','video','Recorded Live',?,1,0)
            ON CONFLICT(video_path) DO NOTHING''',
            (device,system,identity['device_name'],identity['system_name'],path.name,
             str(path.relative_to(root)),str(path.with_suffix('.json').relative_to(root)),
             str(thumb.relative_to(root)) if thumb.is_file() else None,
             path.stat().st_size,meta['created_at'],int(bool(meta.get('watched',False))),meta['duration_ms']))

        from clip_numbers import ensure_numbers
        ensure_numbers(conn)


async def ensure_recording_thumbnail(video, thumb):
    """Bound decoder resources and publish only a completed nonempty JPEG."""
    video, thumb = Path(video), Path(thumb)
    if thumb.is_file() and thumb.stat().st_size > 0:
        return True
    thumb.parent.mkdir(parents=True, exist_ok=True)
    temporary = thumb.with_name(thumb.stem + '.pending.jpg')
    for attempt in range(2):
        proc = await asyncio.create_subprocess_exec(
            'ffmpeg', '-v', 'error', '-y', '-threads', '1', '-i', str(video),
            '-map', '0:v:0', '-an', '-filter_threads', '1',
            '-vf', 'scale=320:-2', '-frames:v', '1', '-threads', '1',
            '-update', '1', str(temporary),
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        try:
            _, error = await asyncio.wait_for(proc.communicate(), 10)
        except asyncio.TimeoutError:
            proc.kill()
            _, error = await proc.communicate()
            error = b'Thumbnail generation timed out. ' + error
        if proc.returncode == 0 and temporary.is_file() and temporary.stat().st_size > 0:
            temporary.replace(thumb)
            return True
        temporary.unlink(missing_ok=True)
        logging.getLogger(__name__).warning(
            'Live recording thumbnail attempt %s failed for %s: %s',
            attempt + 1, video.name, error.decode(errors='replace')[-1500:])
        if attempt == 0:
            await asyncio.sleep(0.25)
    return False


class LiveRecorder:
    def __init__(self, controller):
        self.controller = controller
        self.root = Path(controller.archive_root)
        self.settings = RecordingSettings(self.root/'live_recording_settings.json')
        self.process = None
        self.task = None
        self.stop_event = None
        self.state = {'state':'idle'}
        self.started = 0
        self.input = None

    def status(self):
        result = dict(self.state)
        if result['state'] == 'recording':
            result['elapsed_seconds'] = round(time.monotonic()-self.started,1)
            delivery = self.input.snapshot()
            result.update(input_stalled=delivery['stalled'],
                          input_gap_seconds=delivery['current_gap_seconds'],
                          delivery_gap_count=delivery['gap_count'])
            if delivery['gap_count']:
                result['warning'] = 'Video delivery has been interrupted; saved footage may contain gaps.'
            if delivery['recorder_waiting']:
                result['warning'] = 'Recorder input is delayed; Stop is available.'
        return result

    async def recover(self):
        # Only fully published MP4s with our own manifest can be recovered.
        async with self.controller.archive_lock:
            for sidecar in (self.root/'clips').glob('live-*.json'):
                try:
                    meta=json.loads(sidecar.read_text())
                    video=sidecar.with_suffix('.mp4')
                    if meta.get('local_recording') == 1 and video.is_file():
                        await asyncio.to_thread(catalog_recording,self.controller.catalog_db_path,self.root,video,meta)
                except Exception:
                    import logging
                    logging.getLogger(__name__).exception('Live recording catalog recovery failed')

    async def start(self, url, session_id, identity):
        if self.task is not None and not self.task.done():
            if self.state.get('session_id') != session_id:
                raise ValueError('Another Live View session is recording.')
            return self.status()  # A retried start must not create a second file.
        if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
            raise RuntimeError('Recording requires FFmpeg and FFprobe on the Pi.')
        if shutil.disk_usage(self.root).free < 256*1024*1024:
            raise RuntimeError('Not enough free archive space to start recording.')
        stage=self.root/'.live_recording_pending'
        stage.mkdir(exist_ok=True)
        name='live-'+uuid.uuid4().hex+'-'+datetime.now(timezone.utc).strftime('%Y-%m-%dt%H-%M-%S-00-00')
        temp=stage/(name+'.mp4')
        meta={'local_recording':1,'created_at':datetime.now(timezone.utc).isoformat(),
              'identity':identity,'session_id':session_id}
        limit=self.settings.limit
        # Validate the local relay before spawning a process. FFmpeg receives a
        # cancellable pipe, never a long blocking TCP read or a camera URL.
        RecordingInput(url, None, time.monotonic())
        self.process=await asyncio.create_subprocess_exec(
            'ffmpeg','-hide_banner','-loglevel','error','-nostdin','-y',
            '-analyzeduration','5000000','-probesize','4194304','-fflags','+genpts',
            '-f','mpegts','-i','pipe:0','-map','0:v:0','-map','0:a:0?','-c','copy',
            '-t',str(limit),'-avoid_negative_ts','make_zero','-movflags','+faststart',str(temp),
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE)
        errors=deque(maxlen=12)
        error_task=asyncio.create_task(self._read_errors(self.process,errors))
        self.stop_event=asyncio.Event()
        self.started=time.monotonic()
        self.input = RecordingInput(url, self.process.stdin, self.started)
        self.input.start()
        self._requested_stop_reason = 'manual'
        self.state={'state':'recording','session_id':session_id,'recording_id':name,
                    'max_duration_seconds':limit,'camera':identity['device_name']}
        self.task=asyncio.create_task(self._finish(temp,meta,limit,errors,error_task))
        return self.status()

    async def stop(self, session_id=None, *, reason='manual', wait=True):
        if session_id and self.state.get('session_id') not in (None,session_id):
            raise ValueError('Recording belongs to a different Live View session.')
        if self.task is not None and not self.task.done():
            self._requested_stop_reason = reason
            self.stop_event.set()
            self.state.update(state='finalizing', stop_reason=reason)
            await self.input.close()
            if wait:
                await asyncio.shield(self.task)
        return self.status()

    async def _read_errors(self, proc, errors):
        while True:
            chunk=await proc.stderr.read(1024)
            if not chunk:break
            errors.append(chunk.decode("utf-8",errors="replace"))

    async def _finish(self, temp, meta, limit, errors, error_task):
        proc=self.process
        ended=asyncio.create_task(proc.wait())
        stop=asyncio.create_task(self.stop_event.wait())
        try:
            done,_=await asyncio.wait({ended,stop,self.input.task},timeout=limit,return_when=asyncio.FIRST_COMPLETED)
            reason=(getattr(self, '_requested_stop_reason', 'manual') if self.stop_event.is_set()
                    else self.input.reason if self.input.task in done
                    else 'recorder_ended' if ended in done else 'duration_limit')
            if time.monotonic()-self.started >= limit-0.2:reason='duration_limit'
            capture_wall_seconds = round(time.monotonic() - self.started, 3)
            self.state.update(state='finalizing',stop_reason=reason)
            meta.update(stop_reason=reason, capture_wall_seconds=capture_wall_seconds,
                        max_duration_seconds=limit)
            stop_at = time.monotonic()
            await self.input.close()
            delivery = self.input.snapshot()
            meta['input_stop_seconds'] = round(time.monotonic()-stop_at, 3)
            if proc.returncode is None:
                try:await asyncio.wait_for(asyncio.shield(ended),15)
                except asyncio.TimeoutError:
                    proc.kill();await ended
                    raise RuntimeError('Recorder did not finish safely; incomplete file retained on Pi.')
            await error_task
            if proc.returncode != 0:
                raise RuntimeError('Recording failed: '+''.join(errors)[-1500:])
            probe=await asyncio.create_subprocess_exec('ffprobe','-v','error','-show_streams','-show_format',
                '-show_packets','-show_entries','packet=stream_index,pts_time:stream=index,codec_type:format=duration',
                '-of','json',str(temp),stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
            try:raw,_=await asyncio.wait_for(probe.communicate(),15)
            except BaseException:
                if probe.returncode is None:probe.kill();await probe.wait()
                raise
            data=json.loads(raw)
            duration=float(data.get('format',{}).get('duration',0))
            if probe.returncode != 0 or not math.isfinite(duration) or duration<=0 or not any(s['codec_type']=='video' for s in data.get('streams',[])):
                raise RuntimeError('Recording contains no valid video; it was not added to Recorded Clips.')
            meta['duration_ms']=round(duration*1000)
            meta['has_audio']=any(s['codec_type']=='audio' for s in data['streams'])
            if reason == 'recorder_ended' and duration >= limit-.25:
                reason = meta['stop_reason'] = 'duration_limit'
            timing = media_timing(data)
            difference = round(capture_wall_seconds-duration, 3)
            warning = recording_warning(reason, delivery, timing, difference)
            meta['recording_quality'] = dict(version=1, delivery=delivery, media=timing,
                capture_wall_seconds=capture_wall_seconds, saved_media_seconds=round(duration, 3),
                wall_minus_media_seconds=difference, input_stop_seconds=meta['input_stop_seconds'],
                stop_reason=reason, warning=warning)
            final=self.root/'clips'/temp.name
            thumbs=self.root/'clip_thumbs';thumbs.mkdir(exist_ok=True)
            thumb=thumbs/(temp.stem+'.jpg')
            # Thumbnail failure does not invalidate an otherwise playable recording.
            staged_thumb = temp.with_suffix(".jpg")
            thumbnail_available = await ensure_recording_thumbnail(temp, staged_thumb)
            meta['thumbnail_available'] = thumbnail_available
            diagnostics = dict(stop_reason=reason, capture_wall_seconds=capture_wall_seconds,
                               duration_seconds=round(duration, 3), max_duration_seconds=limit,
                               thumbnail_available=thumbnail_available)
            logging.getLogger(__name__).info('Live recording finalized %s: %s', temp.name, diagnostics)
            if errors:
                logging.getLogger(__name__).warning('Live recording FFmpeg diagnostics %s: %s',
                                                   temp.name, ''.join(errors)[-1500:])
            async with self.controller.archive_lock:
                final.parent.mkdir(exist_ok=True)
                manifest=temp.with_suffix('.json')
                with manifest.open('w') as f:
                    json.dump(meta,f);f.flush();os.fsync(f.fileno())
                manifest.replace(final.with_suffix('.json'))
                temp.replace(final)
                if thumbnail_available:
                    staged_thumb.replace(thumb)
                await asyncio.to_thread(catalog_recording,self.controller.catalog_db_path,self.root,final,meta)
            self.state.update(state='saved',filename=final.name,duration_seconds=round(duration,2),
                              has_audio=meta['has_audio'],capture_wall_seconds=capture_wall_seconds,
                              thumbnail_available=thumbnail_available,warning=warning,
                              recording_quality=meta['recording_quality'],stop_reason=reason)
            async with self.controller.status_changed:
                self.controller.status_revision+=1
                self.controller.status_changed.notify_all()
        except Exception as exc:
            self.state.update(state='failed',error=str(exc))
        finally:
            await self.input.close()
            for task in (stop,ended):
                if not task.done():task.cancel()
            await asyncio.gather(stop,ended,return_exceptions=True)
            if proc.returncode is None:
                proc.kill();await proc.wait()
            await error_task
            if proc.stdin:proc.stdin.close()


def install_recording_api(app,controller,bridge):
    from fastapi import HTTPException
    from pydantic import BaseModel, StrictInt
    recorder=LiveRecorder(controller)
    lock=asyncio.Lock()
    class LimitRequest(BaseModel):
        max_duration_seconds: StrictInt
    class SessionRequest(BaseModel):
        session_id: str
    app.router.add_event_handler('startup',recorder.recover)
    app.router.add_event_handler('shutdown',recorder.stop)
    @app.get('/api/v1/settings/live-recording')
    async def get_settings():return {'max_duration_seconds':recorder.settings.limit}
    @app.put('/api/v1/settings/live-recording')
    async def put_settings(request:LimitRequest):
        try:recorder.settings.save(request.max_duration_seconds)
        except ValueError as e:raise HTTPException(422,str(e)) from e
        return await get_settings()
    @app.get('/api/v1/liveview/recording')
    async def get_recording():return recorder.status()
    def read_recording_quality(catalog_id):
        with contextlib.closing(sqlite3.connect(Path(controller.catalog_db_path).as_uri()+'?mode=ro', uri=True)) as conn:
            row = conn.execute('SELECT source,sidecar_path FROM clips WHERE id=?', (catalog_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Clip not found.')
        if row[0] != 'recorded_live' or not row[1]:
            return {'available': False}
        path = (recorder.root/row[1]).resolve()
        if not path.is_relative_to(recorder.root.resolve()) or path.suffix != '.json':
            raise HTTPException(409, 'Recording metadata path is invalid.')
        try:
            quality = json.loads(path.read_text()).get('recording_quality')
        except (OSError, ValueError):
            quality = None
        return {'available': bool(quality), 'recording_quality': quality}
    @app.get('/api/v1/clips/catalog/{catalog_id}/recording-quality')
    async def get_recording_quality(catalog_id: int):
        return await asyncio.to_thread(read_recording_quality, catalog_id)
    @app.post('/api/v1/liveview/recording/start')
    async def start_recording(request:SessionRequest):
        async with lock:
            try:
                source=bridge.recording_source(request.session_id)
                camera=next((c for c in controller.blink.cameras.values() if str(c.name).strip().casefold()==source['camera'].strip().casefold()),None) if controller.blink else None
                if camera is None:raise ValueError('Camera identity is unavailable.')
                identity={'blink_device_id':str(camera.camera_id),'device_name':camera.name.strip(),
                    'blink_system_id':str(camera.sync.network_id),'system_name':camera.sync.name,
                    'device_type':str(getattr(camera,'product_type','camera'))}
                return await recorder.start(source['url'],request.session_id,identity)
            except ValueError as e:raise HTTPException(409,str(e)) from e
            except RuntimeError as e:raise HTTPException(503,str(e)) from e
    @app.post('/api/v1/liveview/recording/stop')
    async def stop_recording(request:SessionRequest):
        async with lock:
            try:return await recorder.stop(request.session_id, wait=False)
            except ValueError as e:raise HTTPException(409,str(e)) from e
    return recorder,lock
