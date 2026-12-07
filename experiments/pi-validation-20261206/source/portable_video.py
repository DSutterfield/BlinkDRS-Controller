"""Exact source rendering 1.0.1, 2026-12-06; optional replay-local frame reuse."""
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


from functools import lru_cache


def selection_available(executable):
    """Older pinned renderers may omit select; keep their exact linear path."""
    try:
        path=Path(executable).resolve();stamp=path.stat()
        return _selection_available(str(path),stamp.st_size,stamp.st_mtime_ns)
    except OSError:return False


@lru_cache(maxsize=8)
def _selection_available(executable,size,mtime):
    try:
        result=subprocess.run([executable,'-filters'],stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=5,
                              creationflags=0x08000000 if os.name=='nt'else 0)
    except (OSError,subprocess.TimeoutExpired):return False
    return result.returncode==0 and re.search(r'^\s*\S+\s+select\s+V->',result.stdout,re.M)is not None


def plan_frames(reader, indices):
    """Offer a complete caller-derived schedule; legacy readers stay exact."""
    plan=getattr(reader,'plan_frames',None)
    return plan(indices) if callable(plan) else False


def frame_selector(indices):
    """Bound both filter size and parser depth, including sparse schedules."""
    groups=[]
    for i in indices:
        if groups and i==groups[-1][-1]+1:groups[-1].append(i)
        else:groups.append([i])
    if len(groups)>128:return None
    terms=[('between(n\\,'+str(g[0])+'\\,'+str(g[-1])+')')if len(g)>1 else('eq(n\\,'+str(g[0])+')')for g in groups]
    while len(terms)>1:
        terms=['('+terms[i]+'+'+terms[i+1]+')'if i+1<len(terms)else terms[i]for i in range(0,len(terms),2)]
    result=terms[0]if terms else None
    return result if result is not None and len(result)<=8192 else None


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
        self._plan=None;self._plan_set=None;self._selector=None;self._reading_started=False;self._plan_pos=0;self._last_requested=None
    def plan_frames(self,indices):
        if self._reading_started:raise ValueError('Frame schedule must precede source reads')
        self._plan=None;self._plan_set=None;self._selector=None
        from itertools import islice
        values=list(islice(iter(indices),self.health.usable_frames+1))
        if len(values)>self.health.usable_frames or any(type(i)is not int or not 0<=i<self.health.usable_frames for i in values):
            raise ValueError('Frame schedule outside verified source prefix')
        endpoint=min(self.health.usable_frames-1,round(self.capture.get(self.cv2.CAP_PROP_FPS)*8))
        values=tuple(sorted(set(values)|{0,endpoint}))
        selector=frame_selector(values)
        if len(values)==self.health.usable_frames or selector is None or not selection_available(self.executable):return False
        self._plan=values;self._plan_set=frozenset(values);self._selector=selector
        return True
    def _start(self):
        self.errors=tempfile.TemporaryFile()
        filtering='scale=iw:ih:flags=accurate_rnd+bitexact'
        if self._plan is not None:filtering='select='+self._selector+','+filtering
        command=[self.executable,'-v','error','-nostdin','-cpuflags','0','-threads','1','-flags','+bitexact','-err_detect','explode','-fflags','+discardcorrupt','-guess_layout_max','0','-an','-i',self.path,'-map','0:v:0','-vf',filtering,'-fps_mode','passthrough','-pix_fmt','bgr24','-f','rawvideo','-']
        try:self.process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=self.errors,creationflags=0x08000000 if os.name=='nt' else 0)
        except BaseException:self.errors.close();self.errors=None;raise
        self.next_index=0;self.last_frame=None;self._plan_pos=0;self._last_requested=None
    def _planned_read(self,index,scope):
        if self.last_frame is not None and index==self._last_requested:return self.last_frame
        if self.process is None:self._start()
        elif self._last_requested is not None and index<self._last_requested:self._stop();self._start()
        size=self.width*self.height*3
        endpoint=min(self.health.usable_frames-1,round(self.capture.get(self.cv2.CAP_PROP_FPS)*8))
        while self._plan_pos<len(self._plan)and self._plan[self._plan_pos]<=index:
            if self.checkpoint:self.checkpoint()
            at=self._plan[self._plan_pos];parts=[];remaining=size
            while remaining:
                chunk=self.process.stdout.read(remaining)
                if not chunk:
                    self._stop();raise ValueError('Planned source frame could not be decoded')
                parts.append(chunk);remaining-=len(chunk)
            pixels=b''.join(parts)
            from replay_frame_cache import reader_cache
            shared=reader_cache(self)
            if shared is not None:shared.put(at,pixels)
            if scope is not None and at in(0,endpoint)and at not in scope['frames']and scope['bytes']+len(pixels)<=64*1024**2:
                scope['frames'][at]=pixels;scope['bytes']+=len(pixels)
            self._plan_pos+=1
        import numpy as np
        self._last_requested=index;self.next_index=index+1
        self.last_frame=np.frombuffer(pixels,dtype=np.uint8).reshape(self.height,self.width,3)
        return self.last_frame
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
        self._reading_started=True
        from replay_frame_cache import reader_cache
        shared=reader_cache(self)
        if shared is not None:
            pixels=shared.get(index)
            if pixels is not None:
                if self.checkpoint:self.checkpoint()
                import numpy as np
                return np.frombuffer(pixels,dtype=np.uint8).reshape(self.height,self.width,3)
        if self._plan is not None and index not in self._plan_set:
            # A dynamic caller may ask for more; restart the original renderer.
            self._stop();self._plan=None;self._plan_set=None;self._selector=None
            self.next_index=0;self.last_frame=None
        scope=endpoint_scope(self)
        if scope is not None and index in scope['frames']:
            import numpy as np
            return np.frombuffer(scope['frames'][index],dtype=np.uint8).reshape(self.height,self.width,3)
        if self._plan is not None:return self._planned_read(index,scope)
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
            if shared is not None:shared.put(self.next_index,pixels)
            if scope is not None and self.next_index in(0,min(self.health.usable_frames-1,round(self.capture.get(self.cv2.CAP_PROP_FPS)*8)))and self.next_index not in scope['frames']and scope['bytes']+len(pixels)<=64*1024**2:
                scope['frames'][self.next_index]=pixels;scope['bytes']+=len(pixels)
            self.next_index+=1
        import numpy as np
        self.last_frame=np.frombuffer(pixels,dtype=np.uint8).reshape(self.height,self.width,3)
        return self.last_frame
    def close(self):
        self._stop();self.capture.release();self.last_frame=None
