"""Exact bounded route-frame storage 1.1.0, 2026-12-06.

The default remains ordinary in-memory dictionaries. Pi may spool immutable
grayscale arrays to private temporary files, keeping only a bounded LRU in RSS.
No frame, pixel, dtype, order or motion operation is changed.
"""
from collections import OrderedDict
from collections.abc import MutableMapping
from pathlib import Path
import hashlib,os,tempfile
import numpy as np
VERSION='1.1.0'
UPDATED='2026-12-06'

class ExactFrameMap(MutableMapping):
    def __init__(self,limit_bytes,directory=None,*,lazy=False):
        self.limit_bytes=limit_bytes
        self.directory=tempfile.TemporaryDirectory(prefix='blink-route-frames-',dir=directory)
        self.root=Path(self.directory.name)
        self.entries=OrderedDict();self.cache=OrderedDict();self.cache_bytes=0
        self.peak_cache_bytes=0;self.loads=0;self.closed=False;self.lazy=lazy;self.writes=0;self.written_bytes=0
    def _persist(self,key,array):
        shape,size,digest=self.entries[key]
        if digest is not None:return
        view=memoryview(array);file=self.root/(str(key)+'.gray');stage=file.with_suffix('.partial')
        with stage.open('wb')as stream:
            if stream.write(view)!=array.nbytes:raise OSError('Incomplete frame write')
        os.replace(stage,file);self.entries[key]=(shape,size,hashlib.sha256(view).digest());self.writes+=1;self.written_bytes+=size
    def _remember(self,key,array):
        previous=self.cache.pop(key,None)
        if previous is not None:self.cache_bytes-=previous.nbytes
        if array.nbytes<=self.limit_bytes:
            self.cache[key]=array;self.cache_bytes+=array.nbytes
        while self.cache_bytes>self.limit_bytes:
            old_key,old=next(iter(self.cache.items()))
            if self.lazy:self._persist(old_key,old)
            self.cache.popitem(last=False);self.cache_bytes-=old.nbytes
        if array.nbytes>self.limit_bytes and self.lazy:self._persist(key,array)
        self.peak_cache_bytes=max(self.peak_cache_bytes,self.cache_bytes)
        return array
    def __setitem__(self,key,value):
        if self.closed:raise ValueError('Frame store closed')
        if type(key)is not int or not 0<=key<5400:raise ValueError('Invalid frame index')
        source=np.asarray(value)
        if source.dtype!=np.uint8 or source.ndim!=2:raise ValueError('Expected exact uint8 grayscale frame')
        array=np.array(source,copy=True,order='C')
        self.entries[key]=(array.shape,array.nbytes,None)
        if not self.lazy:self._persist(key,array)
        array.flags.writeable=False;self._remember(key,array)
    def __getitem__(self,key):
        if self.closed:raise ValueError('Frame store closed')
        if key in self.cache:
            array=self.cache.pop(key);self.cache[key]=array;return array
        shape,size,digest=self.entries[key];file=self.root/(str(key)+'.gray')
        if digest is None:raise ValueError('Unspilled frame cache entry unavailable')
        if file.stat().st_size!=size:raise ValueError('Stored source frame length changed')
        array=np.fromfile(file,dtype=np.uint8)
        if array.nbytes!=size or hashlib.sha256(memoryview(array)).digest()!=digest:
            raise ValueError('Stored source frame bytes changed')
        array=array.reshape(shape);array.flags.writeable=False;self.loads+=1
        return self._remember(key,array)
    def __delitem__(self,key):
        del self.entries[key];old=self.cache.pop(key,None)
        if old is not None:self.cache_bytes-=old.nbytes
        (self.root/(str(key)+'.gray')).unlink(missing_ok=True)
    def __iter__(self):return iter(self.entries)
    def __len__(self):return len(self.entries)
    def __contains__(self,key):return key in self.entries
    def close(self):
        if self.closed:return
        self.cache.clear();self.entries.clear();self.cache_bytes=0
        self.directory.cleanup();self.closed=True

class FrameStores:
    def __init__(self):
        value=os.environ.get('BLINK_ROUTE_FRAME_CACHE_MB','0')
        if value not in('0','32','64','96','128','256'):raise ValueError('Invalid exact frame-cache budget')
        self.limit=int(value)*1024**2;self.banks=[]
        motion=os.environ.get('BLINK_ROUTE_MOTION_CACHE_MB',value)
        if motion not in('0','32','64','96','128','256','512'):raise ValueError('Invalid exact motion-frame cache budget')
        self.motion_limit=int(motion)*1024**2
        lazy=os.environ.get('BLINK_ROUTE_LAZY_MOTION_SPILL','0')
        if lazy not in('0','1'):raise ValueError('Invalid exact motion-frame spill mode')
        self.lazy_motion=lazy=='1'
        self.directory=os.environ.get('BLINK_ROUTE_FRAME_SPOOL_DIR')or None
        if self.limit and self.directory:
            path=Path(self.directory)
            if path.is_symlink():raise ValueError('Frame spool root must not be a symlink')
            path.mkdir(parents=True,exist_ok=True)
    def bank(self,role=None):
        if role not in(None,'motion'):raise ValueError('Unknown frame bank role')
        limit=self.motion_limit if role=='motion' else self.limit
        if not limit:return {}
        bank=ExactFrameMap(limit,self.directory,lazy=self.lazy_motion and role=='motion');self.banks.append(bank);return bank
    def __enter__(self):return self
    def __exit__(self,*exc):
        try:
            for bank in self.banks:bank.close()
        finally:
            if self.banks:
                # Array data are no longer needed once route association has
                # returned. Only unused allocator pages can be released here.
                try:
                    import ctypes
                    trim=ctypes.CDLL(None).malloc_trim;trim.argtypes=[ctypes.c_size_t];trim.restype=ctypes.c_int;trim(0)
                except(AttributeError,OSError,TypeError):pass
