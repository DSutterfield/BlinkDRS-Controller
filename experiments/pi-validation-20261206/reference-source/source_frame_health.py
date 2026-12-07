"""Verify a source's decoded frame inventory without accepting concealed pixels.

Only one corrupt trailing picture may be omitted. Interior decode failures, missing
packets, timestamp gaps, and ambiguous decoder outcomes fail closed. Archives
and source fingerprints are unchanged; cached plans last one analysis attempt.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from fractions import Fraction
from functools import wraps
from pathlib import Path
import hashlib,logging,os,subprocess,tempfile,shutil

_plans = ContextVar('source_frame_health_plans', default=None)

@contextmanager
def decode_session():
    existing = _plans.get()
    if existing is not None:
        yield existing
        return
    plans = {};token = _plans.set(plans)
    try:yield plans
    finally:_plans.reset(token)

def scoped_decode(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        with decode_session():return function(*args, **kwargs)
    return wrapped

@dataclass(frozen=True)
class SourceHealth:
    source_sha256: str
    source_frames: int
    usable_frames: int
    omitted_tail_frames: tuple

def timeline(text):
    timebase = None;points = []
    for line in text.splitlines():
        if line.startswith('#tb 0:'):
            timebase = Fraction(line.split(':', 1)[1].strip())
        elif line and not line.startswith('#'):
            fields = line.split(',')
            if len(fields) != 6 or fields[0].strip() != '0' or timebase is None:
                raise ValueError('Unsupported source frame inventory')
            points.append(int(fields[2])*timebase)
    if not points or timebase is None or timebase <= 0 or len(set(points)) != len(points):
        raise ValueError('Missing or ambiguous source frame timestamps')
    return timebase, points

def decide(source_sha256, source_frames, packets, decoded, errors):
    if type(source_frames) is not int or not 1 <= source_frames <= 5400:
        raise ValueError('Unsupported source frame count')
    packets = sorted(packets)
    if 'corrupt decoded frame' in errors.lower():
        raise ValueError('Decoder emitted corrupt source pixels; original preserved')
    if len(packets) != source_frames or len(set(packets)) != source_frames:
        raise ValueError('Source packet inventory disagrees with video frame count')
    if decoded == packets and not errors.strip():
        return SourceHealth(source_sha256,source_frames,source_frames,())
    if source_frames > 1 and decoded == packets[:-1] and errors.strip():
        return SourceHealth(source_sha256,source_frames,source_frames-1,(source_frames-1,))
    raise ValueError('Source has damaged or missing frames beyond one corrupt trailing picture; original preserved')

def inspect_source(path, source_frames, executable, checkpoint=None):
    path = Path(path);renderer = Path(executable).resolve()
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for data in iter(lambda:source.read(1024*1024), b''):digest.update(data)
    fingerprint = digest.hexdigest();stamp = renderer.stat()
    key = (fingerprint,source_frames,str(renderer),stamp.st_size,stamp.st_mtime_ns)
    plans = _plans.get()
    if plans is not None and key in plans:return plans[key]
    def run(arguments,level='error',program=None):
        if checkpoint:checkpoint()
        try:
            result = subprocess.run([str(program or renderer),'-v',level,'-nostdin',*arguments],
                stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=45,
                creationflags=0x08000000 if os.name=='nt' else 0)
        except subprocess.TimeoutExpired as error:
            raise ValueError('Source frame-integrity verification timed out') from error
        if checkpoint:checkpoint()
        if result.returncode:
            raise ValueError('Source frame-integrity verification failed: '+result.stderr.strip()[-500:])
        return result
    # Audio is never analyzed here. Disable layout guessing at the input rather
    # than filtering stderr: all video warnings must remain integrity failures.
    # Container/encoded-packet inventory must not decode the whole short video
    # merely to estimate stream metadata. The strict pass below still decodes
    # every frame, rejects interior damage, and proves any omitted final frame.
    packet_probe = ['-analyzeduration','1','-probesize','32','-fpsprobesize','0']
    packet_result = run(['-copyts','-guess_layout_max','0','-an',*packet_probe,'-i',str(path),'-map','0:v:0','-an','-c:v','copy','-f','framehash','-hash','sha256','-'])
    timebase,packets = timeline(packet_result.stdout)
    if packet_result.stderr.strip():raise ValueError('Source packet inventory could not be verified')
    strict = run(['-cpuflags','0','-threads','1','-flags','+bitexact','-err_detect','explode','-fflags','+discardcorrupt',
        '-copyts','-guess_layout_max','0','-an','-i',str(path),'-map','0:v:0','-an','-c:v','wrapped_avframe','-enc_time_base',str(timebase),
        '-fps_mode','passthrough','-f','framehash','-hash','sha256','-'],level='warning')
    _,decoded = timeline(strict.stdout)
    try:health = decide(fingerprint,source_frames,packets,decoded,strict.stderr)
    except ValueError:
        if 'corrupt decoded frame' not in strict.stderr.lower() or source_frames<2:raise
        # A decoder can emit a damaged final picture instead of dropping it.
        # Prove the entire encoded prefix separately; never accept concealed pixels.
        def packet_identity(text):
            tb,points=timeline(text)
            rows=[line.split(',')for line in text.splitlines()if line and not line.startswith('#')]
            return [(point,int(row[4]),row[5].strip())for point,row in zip(points,rows)]
        original_packets=packet_identity(packet_result.stdout)
        if len(original_packets)!=source_frames or len(set(packets))!=source_frames:raise
        timescale=1/timebase
        if timescale.denominator!=1 or not 1<=timescale<=1000000:raise
        # Container-only stream copy may use the system muxer (the minimal Pi
        # renderer has no MP4 writer). Its output is untrusted until FFmpeg9
        # verifies EVERY retained encoded packet hash, size and timestamp.
        muxer=(shutil.which('ffmpeg') or renderer) if os.name!='nt' else renderer
        with tempfile.TemporaryDirectory(prefix='blink-verified-prefix-')as folder:
            prefix=Path(folder)/'prefix.mp4'
            remux=run(['-copyts','-guess_layout_max','0','-an',*packet_probe,'-i',str(path),'-map','0:v:0','-an',
                '-c:v','copy','-frames:v',str(source_frames-1),'-video_track_timescale',str(int(timescale)),str(prefix)],program=muxer)
            if remux.stderr.strip():raise ValueError('Source prefix copy failed integrity verification')
            inventory=run(['-copyts','-guess_layout_max','0','-an',*packet_probe,'-i',str(prefix),'-map','0:v:0','-an','-c:v','copy','-f','framehash','-hash','sha256','-'])
            if inventory.stderr.strip() or packet_identity(inventory.stdout)!=original_packets[:-1]:
                raise ValueError('Source prefix packet bytes or timestamps changed')
            verified=run(['-cpuflags','0','-threads','1','-flags','+bitexact','-err_detect','explode','-fflags','+discardcorrupt',
                '-copyts','-guess_layout_max','0','-an','-i',str(prefix),'-map','0:v:0','-an','-c:v','wrapped_avframe','-enc_time_base',str(timebase),
                '-fps_mode','passthrough','-f','framehash','-hash','sha256','-'],level='warning')
            _,prefix_decoded=timeline(verified.stdout)
            if verified.stderr.strip() or prefix_decoded!=packets[:-1]:
                raise ValueError('Source has damaged or missing frames inside retained prefix; original preserved')
        health=SourceHealth(fingerprint,source_frames,source_frames-1,(source_frames-1,))
    if plans is not None:plans[key] = health
    if health.omitted_tail_frames:
        logging.warning('Source video %s has one corrupt final frame (%s); analyzing the verified prefix only; original retained',path.name,source_frames-1)
    return health

class SourceCapture:
    def __init__(self,capture,count_property,usable_frames):
        self.original=capture;self.count_property=count_property;self.usable_frames=usable_frames
    def get(self,property):
        return self.usable_frames if property==self.count_property else self.original.get(property)
    def __getattr__(self,name):return getattr(self.original,name)
