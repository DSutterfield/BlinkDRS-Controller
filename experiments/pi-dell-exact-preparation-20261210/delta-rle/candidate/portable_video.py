"""Exact source rendering 1.1.0, 2026-12-09: attempt-scoped validation cache."""
import os,subprocess,shutil,tempfile,math,re
from contextvars import ContextVar
from functools import wraps
VERSION="1.1.0"
UPDATED="2026-12-09"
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

"""Attempt-local exact-pixel cache internals, 1.0.0, 2026-12-09."""
from contextlib import contextmanager
import hashlib,threading

_VALIDATION_CACHE_BYTES = 128 * 1024**2
_validation_cache = ContextVar('portable_validation_frames', default=None)

def _file_stamp(path):
    s=path.stat()
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def _digest_file(path):
    h=hashlib.sha256()
    with path.open('rb')as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

class ValidationFrameCache:
    """Exact immutable BGR suffix; never a source/renderer verification bypass."""
    def __init__(self,path,indices,source_sha256,limit_bytes=_VALIDATION_CACHE_BYTES):
        if type(limit_bytes)is not int or not 1<=limit_bytes<=_VALIDATION_CACHE_BYTES:raise ValueError('Invalid validation frame-cache bound')
        if not isinstance(source_sha256,str)or not re.fullmatch('[a-f0-9]{64}',source_sha256):raise ValueError('Invalid validation source digest')
        from itertools import islice
        values=list(islice(iter(indices),5401))
        if len(values)>5400 or any(type(i)is not int or not 0<=i<5400 for i in values):raise ValueError('Invalid validation frame indices')
        self.path=Path(path);self.resolved=str(self.path.resolve());self.source_sha256=source_sha256
        self.owner_thread=threading.get_ident();self.source_stamp=_file_stamp(self.path)
        if _digest_file(self.path)!=source_sha256 or _file_stamp(self.path)!=self.source_stamp:raise ValueError('Validation frame source changed')
        self.encoding=os.environ.get('BLINK_ROUTE_VALIDATION_CACHE_ENCODING','raw')
        if self.encoding not in('raw','zlib1','delta-rle'):raise ValueError('Invalid validation cache encoding')
        self.indices=frozenset(values);self.limit_bytes=limit_bytes;self.frames={};self.bytes=0;self.binding=None;self.renderer=None;self.renderer_stamp=None;self.renderer_digest=None;self.closed=False;self.disabled=False
        self.stats=dict(encoding=self.encoding,compressed_frames=0,raw_fallbacks=0,decompressed_hits=0,compression_seconds=0.,decompression_seconds=0.,raw_input_bytes=0,encoded_bytes=0,version='1.1.0',limit_bytes=limit_bytes,planned_indices=len(self.indices),hits=0,misses=0,evictions=0,stored_frames=0,peak_bytes=0,completed=False,frames_cleared=False,allocation_fallbacks=0)
    def _check_source(self):
        if self.closed:raise ValueError('Validation frame cache closed')
        if _file_stamp(self.path)!=self.source_stamp:raise ValueError('Validation frame source changed')
    def check(self,reader):
        if threading.get_ident()!=self.owner_thread:return False
        self._check_source()
        if str(Path(reader.path).resolve())!=self.resolved:return False
        if reader.health.source_sha256!=self.source_sha256:raise ValueError('Validation source fingerprint changed')
        renderer=Path(reader.executable);stamp=_file_stamp(renderer)
        key=(reader.health.source_frames,reader.health.usable_frames,reader.width,reader.height,reader.capture.get(reader.cv2.CAP_PROP_FPS),str(renderer.resolve()),stamp)
        if self.binding is None:
            if any(i>=reader.health.usable_frames for i in self.indices):raise ValueError('Validation cache index outside source prefix')
            self.binding=key;self.renderer=renderer;self.renderer_stamp=stamp
            self.renderer_digest=_digest_file(renderer);self.stats['renderer_sha256']=self.renderer_digest
            if _file_stamp(renderer)!=stamp:raise ValueError('Validation renderer changed')
        elif key!=self.binding:raise ValueError('Validation renderer or source geometry changed')
        return True
    def get(self,index,reader):
        if not self.check(reader):return None
        if self.disabled:self.stats['misses']+=1;return None
        value=self.frames.get(index)
        if value is None:self.stats['misses']+=1;return None
        self.stats['hits']+=1
        import numpy as np
        try:
            if isinstance(value,tuple):
                compressed,value=value
                if compressed:
                    import zlib,time
                    started=time.monotonic();decoder=zlib.decompressobj();size=reader.height*reader.width*3
                    try:pixels=decoder.decompress(value,size+1)
                    except zlib.error as error:raise ValueError('Corrupt exact validation frame cache')from error
                    if len(pixels)!=size or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:raise ValueError('Invalid exact validation frame cache length')
                    if self.encoding=='delta-rle':
                        planes=np.frombuffer(pixels,dtype=np.uint8).reshape(3,reader.height,reader.width);image=np.empty((reader.height,reader.width,3),dtype=np.uint8)
                        image[:,:,0]=planes[0];np.add(planes[0],planes[1],out=image[:,:,1]);np.add(image[:,:,1],planes[2],out=image[:,:,2]);value=image.tobytes(order='C')
                    else:value=pixels
                    self.stats['decompressed_hits']+=1;self.stats['decompression_seconds']+=time.monotonic()-started
            return np.frombuffer(value,dtype=np.uint8).reshape(reader.height,reader.width,3)
        except MemoryError:self.disable_for_pressure();return None
    def disable_for_pressure(self):
        self.frames.clear();self.bytes=0;self.disabled=True;self.stats['allocation_fallbacks']+=1;self.stats['disabled_reason']='allocation_pressure'
    def remember(self,index,image,reader):
        if not self.check(reader)or self.disabled or index not in self.indices or index in self.frames:return
        shape=(reader.height,reader.width,3)
        if image.shape!=shape or image.dtype.name!='uint8':raise ValueError('Unexpected validation source pixels')
        size=image.nbytes
        if size>self.limit_bytes and self.encoding=='raw':return
        try:
            data=image.tobytes(order='C')
            if len(data)!=size:raise ValueError('Incomplete validation source frame')
            if self.encoding in('zlib1','delta-rle'):
                import zlib,time
                started=time.monotonic()
                if self.encoding=='delta-rle':
                    import numpy as np
                    planes=np.empty((3,reader.height,reader.width),dtype=np.uint8);planes[0]=image[:,:,0]
                    np.subtract(image[:,:,1],image[:,:,0],out=planes[1]);np.subtract(image[:,:,2],image[:,:,1],out=planes[2])
                    compressor=zlib.compressobj(1,zlib.DEFLATED,15,8,zlib.Z_RLE);encoded=compressor.compress(planes)+compressor.flush()
                else:encoded=zlib.compress(data,1)
                self.stats['compression_seconds']+=time.monotonic()-started
                compressed=len(encoded)<len(data);data=(compressed,encoded if compressed else data)
                size=len(data[1])+256
                self.stats['compressed_frames'if compressed else'raw_fallbacks']+=1
                self.stats['raw_input_bytes']+=image.nbytes;self.stats['encoded_bytes']+=len(data[1])
        except MemoryError:self.disable_for_pressure();return
        if size>self.limit_bytes:return
        if self.bytes+size>self.limit_bytes and self.frames and index<=min(self.frames):return
        while self.bytes+size>self.limit_bytes and self.frames:
            key=min(self.frames);value=self.frames.pop(key);self.bytes-=len(value[1])+256 if isinstance(value,tuple)else len(value);self.stats['evictions']+=1
        try:self.frames[index]=data
        except MemoryError:self.disable_for_pressure();return
        self.bytes+=size;self.stats['stored_frames']+=1;self.stats['peak_bytes']=max(self.stats['peak_bytes'],self.bytes)
    def finish(self):
        self._check_source()
        if _digest_file(self.path)!=self.source_sha256 or _file_stamp(self.path)!=self.source_stamp:raise ValueError('Validation frame source changed')
        if self.renderer is not None and (_file_stamp(self.renderer)!=self.renderer_stamp or _digest_file(self.renderer)!=self.renderer_digest):raise ValueError('Validation renderer changed')
        self.stats['completed']=True
    def close(self):
        self.frames.clear();self.bytes=0;self.closed=True;self.stats['frames_cleared']=True

@contextmanager
def validation_frames(path,indices,source_sha256):
    """One replay lifetime. Nested/helper analyses allocate no second cache."""
    if _validation_cache.get()is not None or _endpoints.get()is not None:
        token=_validation_cache.set(None)
        try:yield None
        finally:_validation_cache.reset(token)
        return
    try:cache=ValidationFrameCache(path,indices,source_sha256)
    except MemoryError:
        token=_validation_cache.set(None)
        try:yield None
        finally:_validation_cache.reset(token)
        return
    token=_validation_cache.set(cache)
    try:
        yield cache
        cache.finish()
    finally:
        cache.close();_validation_cache.reset(token)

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
        self.path=str(path);self.cv2=cv2;self.checkpoint=checkpoint;self._closed=False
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
        if getattr(self,'_closed',False):raise ValueError('Portable reader closed')
        cache=_validation_cache.get()
        if cache is None:return self._read_source(index)
        # Keep native bounds/plan/cancellation semantics even on a cache hit.
        if type(index)is not int or index<0:raise ValueError('Invalid portable frame index')
        if index>=self.health.usable_frames:raise ValueError('Frame is outside the verified source prefix')
        self._reading_started=True
        if self._plan is not None and index not in self._plan_set:
            self._stop();self._plan=None;self._plan_set=None;self._selector=None;self.next_index=0;self.last_frame=None
        if self.checkpoint:self.checkpoint()
        value=cache.get(index,self)
        if value is not None:return value
        value=self._read_source(index);cache.remember(index,value,self);return value
    def _read_source(self,index):
        if type(index) is not int or index<0:raise ValueError('Invalid portable frame index')
        if index>=self.health.usable_frames:raise ValueError('Frame is outside the verified source prefix')
        self._reading_started=True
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
            if scope is not None and self.next_index in(0,min(self.health.usable_frames-1,round(self.capture.get(self.cv2.CAP_PROP_FPS)*8)))and self.next_index not in scope['frames']and scope['bytes']+len(pixels)<=64*1024**2:
                scope['frames'][self.next_index]=pixels;scope['bytes']+=len(pixels)
            self.next_index+=1
        import numpy as np
        self.last_frame=np.frombuffer(pixels,dtype=np.uint8).reshape(self.height,self.width,3)
        return self.last_frame
    def close(self):
        self._closed=True
        self._stop();self.capture.release();self.last_frame=None
