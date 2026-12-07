"""Cancellable same-session recording input; no camera requests or reconnects."""
import asyncio
import contextlib
import time
from urllib.parse import urlsplit


class RecordingInput:
    def __init__(self, url, sink, started, *, report_after=2.0, stall_limit=20.0):
        address = urlsplit(url)
        if (address.scheme != 'tcp' or address.hostname not in ('127.0.0.1', '::1')
                or not address.port or address.username or address.password
                or address.path or address.query or address.fragment):
            raise ValueError('Recording requires the local Live View relay.')
        self.address = address
        self.sink = sink
        self.started = started
        self.report_after = report_after
        self.stall_limit = stall_limit
        self.writer = None
        self.task = None
        self.reason = None
        self.connected_at = None
        self.first_payload = None
        self.last_payload = None
        self.idle_anchor = started
        self.draining = None
        self.max_sink_wait = 0.0
        self.closed_at = None
        self.bytes = 0
        self.gaps = []
        self.gap_count = 0
        self.max_gap = 0.0
        self.gap = None

    def start(self):
        self.task = asyncio.create_task(self._run())

    def _observe_gap(self, now, recovered=False):
        anchor = self.idle_anchor
        seconds = now - anchor
        if seconds < self.report_after:
            return
        if self.gap is None:
            self.gap_count += 1
            self.gap = {'from_capture_seconds': round(anchor-self.started, 3),
                        'seconds': 0.0, 'recovered': False,
                        'kind': 'delivery' if self.last_payload is not None else 'startup'}
            if len(self.gaps) < 128:
                self.gaps.append(self.gap)
        self.max_gap = max(self.max_gap, seconds)
        self.gap['seconds'] = round(seconds, 3)
        self.gap['recovered'] = recovered
        if recovered:
            self.gap = None

    async def _run(self):
        try:
            reader, self.writer = await asyncio.wait_for(asyncio.open_connection(
                self.address.hostname, self.address.port), 5)
            self.connected_at = time.monotonic()
            while True:
                try:
                    data = await asyncio.wait_for(reader.read(65536), .25)
                except asyncio.TimeoutError:
                    now = time.monotonic()
                    self._observe_gap(now)
                    anchor = self.idle_anchor
                    if now-anchor >= self.stall_limit:
                        self.reason = 'delivery_timeout'
                        break
                    continue
                now = time.monotonic()
                if not data:
                    self._observe_gap(now)
                    self.reason = 'stream_ended'
                    break
                self._observe_gap(now, recovered=True)
                self.first_payload = self.first_payload if self.first_payload is not None else now
                self.last_payload = now
                self.bytes += len(data)
                self.sink.write(data)
                self.draining = time.monotonic()
                try:
                    await asyncio.wait_for(self.sink.drain(), self.stall_limit)
                except asyncio.TimeoutError:
                    self.reason = 'recorder_backpressure'
                    break
                self.max_sink_wait = max(self.max_sink_wait, time.monotonic()-self.draining)
                self.draining = None
                self.idle_anchor = time.monotonic()
        except asyncio.CancelledError:
            self.reason = self.reason or 'cancelled'
            raise
        except (ConnectionError, OSError, asyncio.TimeoutError):
            self.reason = 'input_error'
        finally:
            if self.draining is None:
                self._observe_gap(time.monotonic())
            else:
                self.max_sink_wait = max(self.max_sink_wait, time.monotonic()-self.draining)
            if self.writer is not None:
                self.writer.close()
            self.sink.close()  # EOF wakes FFmpeg even while upstream is silent.
            self.closed_at = time.monotonic()

    async def close(self):
        if self.task is not None and not self.task.done():
            self.task.cancel()
        if self.task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await self.task

    def snapshot(self):
        now = self.closed_at or time.monotonic()
        if self.closed_at is None and self.draining is None:
            self._observe_gap(now)
        offset = lambda value: round(value-self.started, 3) if value is not None else None
        anchor = self.idle_anchor
        sink_wait = now-self.draining if self.draining is not None else 0.0
        return dict(bytes_received=self.bytes, connected_capture_seconds=offset(self.connected_at),
                    first_payload_capture_seconds=offset(self.first_payload),
                    last_payload_capture_seconds=offset(self.last_payload),
                    input_closed_capture_seconds=offset(self.closed_at),
                    input_end_reason=self.reason, gap_count=self.gap_count,
                    max_gap_seconds=round(self.max_gap, 3), gaps=[dict(g) for g in self.gaps],
                    gap_details_truncated=self.gap_count > len(self.gaps),
                    max_recorder_wait_seconds=round(max(self.max_sink_wait, sink_wait), 3),
                    recorder_waiting=self.closed_at is None and sink_wait >= self.report_after,
                    stalled=self.closed_at is None and self.draining is None and now-anchor >= self.report_after,
                    current_gap_seconds=round(now-anchor, 3) if now-anchor >= self.report_after else 0.0)
