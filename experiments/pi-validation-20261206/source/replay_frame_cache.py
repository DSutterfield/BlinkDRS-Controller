"""Exact replay-local source frame reuse 1.1.0, 2026-12-06.

Only original renderer bytes are retained, never decoded helper evidence.
256MiB RAM and1GiB spill bounds; no reuse across replay attempts.
"""
from pathlib import Path
from contextvars import ContextVar
from collections import OrderedDict
from functools import wraps
import hashlib,os,tempfile
VERSION='1.1.0';UPDATED='2026-12-06'
_scope=ContextVar('pi_exact_replay_frames',default=None)

class FrameCache:
 def __init__(self,path,wanted,ram=256*1024**2,disk=1024*1024**2,directory=None):
  self.path=str(Path(path).resolve());self.wanted=frozenset(wanted);self.key=None
  self.ram=ram;self.disk=disk;self.entries={};self.hot=OrderedDict();self.hot_bytes=0;self.disk_bytes=0
  self.temp=tempfile.TemporaryDirectory(prefix='blink-replay-original-',dir=directory);self.root=Path(self.temp.name)
  self.hits=0;self.stored=0
 def put(self,index,pixels):
  if index not in self.wanted or index in self.entries:return
  pixels=bytes(pixels);size=len(pixels);victims=[];freed=0
  if size<=self.ram:
   for key,value in self.hot.items():
    if self.hot_bytes-freed+size<=self.ram:break
    victims.append((key,value));freed+=len(value)
   if self.disk_bytes+freed>self.disk:return
   for key,value in victims:
    self.spill(key,value);self.hot.pop(key);self.hot_bytes-=len(value)
   self.entries[index]=(size,hashlib.sha256(pixels).digest(),None);self.hot[index]=pixels;self.hot_bytes+=size
  else:
   if self.disk_bytes+size>self.disk:return
   self.entries[index]=(size,hashlib.sha256(pixels).digest(),None);self.spill(index,pixels)
  self.stored+=1
 def spill(self,index,pixels):
  file=self.root/(str(index)+'.bgr')
  with file.open('xb')as f:
   if f.write(pixels)!=len(pixels):raise OSError('Incomplete replay-frame write')
  size,digest,_=self.entries[index];self.entries[index]=(size,digest,file.stat().st_mtime_ns);self.disk_bytes+=size
 def get(self,index):
  if index not in self.entries:return None
  pixels=self.hot.get(index)
  if pixels is None:
   size,digest,mtime=self.entries[index];file=self.root/(str(index)+'.bgr');stamp=file.stat()
   if stamp.st_size!=size or stamp.st_mtime_ns!=mtime:raise ValueError('Replay frame bytes changed')
   pixels=file.read_bytes()
   if len(pixels)!=size or hashlib.sha256(pixels).digest()!=digest:raise ValueError('Replay frame bytes changed')
   # A sequential second pass must not evict its unread warm frames.
  self.hits+=1;return pixels
 def close(self):
  self.hot.clear();self.entries.clear();self.hot_bytes=0;self.temp.cleanup()

def replay_frames(function):
 @wraps(function)
 def wrapped(packet,observations,manifest,video,*args,**kwargs):
  if os.environ.get('BLINK_PI_REPLAY_FRAME_CACHE')!='1':return function(packet,observations,manifest,video,*args,**kwargs)
  proof=packet.get('route_evidence')or{}
  if not isinstance(proof,dict):return function(packet,observations,manifest,video,*args,**kwargs)
  if not proof.get('details'):return function(packet,observations,manifest,video,*args,**kwargs)
  data=proof.get('data')or{}
  if not isinstance(data,dict):return function(packet,observations,manifest,video,*args,**kwargs)
  count=data.get('count');fps=data.get('fps')
  if type(count)is not int or not 1<=count<=5400 or not isinstance(fps,(int,float))or not .01<=fps<=120:
   return function(packet,observations,manifest,video,*args,**kwargs)
  # These are performance hints only. Every source/crop/route check still runs.
  step=max(1,round(fps*.5));wanted={i for i in range(0,count,2)if i%step<2}|{0,count-1,min(count-1,round(fps*8))}
  items=list(observations)+list(proof.get('details')or[])+list(proof.get('native')or[])
  if any(not isinstance(i,dict)or not isinstance(i.get('views',[]),list)for i in items):return function(packet,observations,manifest,video,*args,**kwargs)
  for item in items:
   for v in [item]+list(item.get('views')or[]):
    if not isinstance(v,dict):continue
    t=v.get('crop_seconds',v.get('seconds'))
    if isinstance(t,(int,float))and 0<=t<count/fps:wanted.add(round(t*fps))
  proposals=data.get('proposals')or[]
  if not isinstance(proposals,list):return function(packet,observations,manifest,video,*args,**kwargs)
  proposal_frames={q['frame']for q in proposals if isinstance(q,dict)and type(q.get('frame'))is int and 0<=q['frame']<count}
  # Newly recovered detail candidates can need dense bridge frames later.
  # Retain a conservative original-pixel superset; no bridge is authorized here.
  for item in items:
   if item.get('embedding'):continue
   for t in(item.get('first_seen_seconds'),item.get('crop_seconds')):
    if type(t)not in(int,float)or not 0<=t<count/fps:continue
    end=round(t*fps);start=max(0,int(__import__('math').ceil(end-3*fps)))
    wanted.update(i for i in range(start,end+1)if i%2==0)
    wanted.add(end);wanted.update(i for i in proposal_frames if start<=i<=end)
  wanted={i for i in wanted if 0<=i<count}
  cache=FrameCache(video,wanted,directory=os.environ.get('BLINK_ROUTE_FRAME_SPOOL_DIR')or None);token=_scope.set(cache)
  try:return function(packet,observations,manifest,video,*args,**kwargs)
  finally:
   try:cache.close()
   finally:_scope.reset(token)
 return wrapped

def reader_cache(reader):
 cache=_scope.get()
 if cache is None or cache.path!=str(Path(reader.path).resolve()):return None
 h=reader.health;exe=Path(reader.executable).resolve();stamp=exe.stat()
 key=(h.source_sha256,h.source_frames,h.usable_frames,str(exe),stamp.st_size,stamp.st_mtime_ns,reader.width,reader.height,reader.capture.get(reader.cv2.CAP_PROP_FPS))
 if cache.key is None:cache.key=key
 return cache if cache.key==key else None
