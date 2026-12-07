"""Opt-in, exact cross-platform source rendering. Never accepts pixel tolerances."""
import os,subprocess,shutil,tempfile,math,re
from contextvars import ContextVar
from functools import wraps
from pathlib import Path

_endpoints=ContextVar('portable_endpoint_frames',default=None)

def endpoint_frames(function):
    """Reuse only two exact immutable frames within one helper analysis."""
    @wraps(function)
    def wrapped(manifest,video,*args,**kwargs):
        if os.environ.get('BLINK_CAT_PRESENCE_PATHS')!='1':return function(manifest,video,*args,**kwargs)
        scope=dict(path=str(Path(video).resolve()),key=None,frames={},bytes=0)
        token=_endpoints.set(scope)
        try:return function(manifest,video,*args,**kwargs)
        finally:scope['frames'].clear();_endpoints.reset(token)
    return wrapped

def endpoint_scope(reader):
    scope=_endpoints.get()
    if scope is None or scope['path']!=str(Path(reader.path).resolve()):return None
    stamp=Path(reader.executable).stat();h=reader.health
    key=(h.source_sha256,h.source_frames,h.usable_frames,str(Path(reader.executable).resolve()),stamp.st_size,stamp.st_mtime_ns,reader.width,reader.height,reader.capture.get(reader.cv2.CAP_PROP_FPS))
    if scope['key']is None:scope['key']=key
    return scope if scope['key']==key else None
from pathlib import Path

RENDERING='ffmpeg-bitexact-bgr24-linear-exact-v1'
def enabled():return os.environ.get('BLINK_PORTABLE_SOURCE')=='1'

def source_renderer():
    """Require the same decoder release for integrity and pixel rendering.

    Distribution FFmpeg versions disagree on whether some truncated H.264
    pictures are valid. Never silently fall back to a different release.
    """
    bundled=Path(__file__).resolve().parent/'source-renderer'/('ffmpeg.exe' if os.name=='nt' else 'ffmpeg')
    executable=os.environ.get('BLINK_SOURCE_FFMPEG') or (str(bundled) if bundled.is_file() else shutil.which('ffmpeg'))
    if not executable:raise ValueError('Portable source renderer unavailable; FFmpeg 9.0 required')
    try:
        version=subprocess.run([executable,'-version'],stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=5,
            creationflags=0x08000000 if os.name=='nt' else 0)
    except (OSError,subprocess.TimeoutExpired)as error:
        raise ValueError('Portable source renderer version could not be verified')from error
    if version.returncode or not re.match(r'^ffmpeg version 9\.0(?:\s|[-+])',version.stdout):
        raise ValueError('Portable source renderer must be FFmpeg 9.0 on helper and controller')
    return executable

def preview(cv2,image):
    scale=min(1.,256/max(image.shape[:2]))
    return cv2.resize(image,(max(1,int(image.shape[1]*scale)),max(1,int(image.shape[0]*scale))),interpolation=cv2.INTER_LINEAR_EXACT if enabled() else cv2.INTER_LINEAR)

class Reader:
    def __init__(self,path,cv2,checkpoint=None):
        self.path=str(path);self.cv2=cv2;self.checkpoint=checkpoint
        self.capture=cv2.VideoCapture(self.path)
        self.width=int(self.capture.get(cv2.CAP_PROP_FRAME_WIDTH));self.height=int(self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if not self.capture.isOpened() or not 1<=self.width<=4096 or not 1<=self.height<=4096:
            self.capture.release();raise ValueError('Unsupported portable source dimensions')
        fps=self.capture.get(cv2.CAP_PROP_FPS);count=self.capture.get(cv2.CAP_PROP_FRAME_COUNT)
        if not math.isfinite(fps) or not .01<=fps<=120 or not math.isfinite(count) or not 1<=count<=45*fps:
            self.capture.release();raise ValueError(f'Unsupported portable source duration: {count:g} frames at {fps:g} fps; original retained')
        try:self.executable=source_renderer()
        except BaseException:
            self.capture.release();raise
        from source_frame_health import inspect_source,SourceCapture
        try:self.health=inspect_source(path,int(count),self.executable,checkpoint)
        except BaseException:
            self.capture.release();raise
        self.capture=SourceCapture(self.capture,cv2.CAP_PROP_FRAME_COUNT,self.health.usable_frames)
        self.process=None;self.errors=None;self.next_index=0;self.last_frame=None
    def _start(self):
        self.errors=tempfile.TemporaryFile()
        command=[self.executable,'-v','error','-nostdin','-cpuflags','0','-threads','1','-flags','+bitexact','-err_detect','explode','-fflags','+discardcorrupt','-guess_layout_max','0','-an','-i',self.path,'-map','0:v:0','-vf','scale=iw:ih:flags=accurate_rnd+bitexact','-fps_mode','passthrough','-pix_fmt','bgr24','-f','rawvideo','-']
        self.process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=self.errors,creationflags=0x08000000 if os.name=='nt' else 0)
        self.next_index=0
        self.last_frame=None
    def _stop(self):
        if self.process:
            self.process.stdout.close()
            if self.process.poll() is None:
                self.process.terminate()
                try:self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:self.process.kill();self.process.wait(timeout=3)
            self.process=None
        if self.errors:self.errors.close();self.errors=None
    def read(self,index):
        return self._read(index).copy()
    def read_view(self,index):
        """Borrow immutable decoded pixels for read-only motion processing."""
        return self._read(index)
    def _read(self,index):
        if type(index) is not int or index<0:raise ValueError('Invalid portable frame index')
        if index>=self.health.usable_frames:raise ValueError('Frame is outside the verified source prefix')
        scope=endpoint_scope(self)
        if scope is not None and index in scope['frames']:
            import numpy as np
            return np.frombuffer(scope['frames'][index],dtype=np.uint8).reshape(self.height,self.width,3)
        if self.last_frame is not None and index==self.next_index-1:return self.last_frame
        if self.process is None:self._start()
        elif index<self.next_index:self._stop();self._start()
        size=self.width*self.height*3
        while self.next_index<=index:
            if self.checkpoint:self.checkpoint()
            chunks=[];remaining=size
            while remaining:
                chunk=self.process.stdout.read(remaining)
                if not chunk:raise ValueError('Portable source frame could not be decoded')
                chunks.append(chunk);remaining-=len(chunk)
            pixels=b''.join(chunks)
            if scope is not None and self.next_index in(0,min(self.health.usable_frames-1,round(self.capture.get(self.cv2.CAP_PROP_FPS)*8)))and self.next_index not in scope['frames']and scope['bytes']+len(pixels)<=64*1024**2:
                scope['frames'][self.next_index]=pixels;scope['bytes']+=len(pixels)
            self.next_index+=1
        import numpy as np
        self.last_frame=np.frombuffer(pixels,dtype=np.uint8).reshape(self.height,self.width,3)
        return self.last_frame
    def close(self):
        self._stop();self.capture.release();self.last_frame=None
