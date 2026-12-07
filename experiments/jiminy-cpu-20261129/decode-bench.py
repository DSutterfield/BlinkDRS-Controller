from pathlib import Path
import os,sys,json,time,hashlib,ctypes as C
from ctypes import wintypes as W
P=Path(__file__).resolve().parent;role=sys.argv[1];tag=sys.argv[2];cid=int(sys.argv[3])if len(sys.argv)>3 else 40019;c=json.loads((P/'config.json').read_text());sys.path[:0]=[str(P/role),*c['libraries']];os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',BLINK_PORTABLE_SOURCE='1',BLINK_CAT_PRESENCE_PATHS='1',BLINK_SOURCE_FFMPEG=c['source_ffmpeg']);from pc_helper_background import background_priority;background_priority()
import cv2;cv2.setNumThreads(3)
import portable_video as pv
from source_frame_health import scoped_decode
from pc_helper_wire import sha
source_slot={40019:1,39291:2,39336:3}[cid];events=json.loads((P/'rounds/0-candidate'/str(source_slot)/'decode-trace.json').read_text());readers={};stats=dict(bytes_read=0,decoder_cpu_seconds=0.,starts=0,reads=0,peak_cache_bytes=0)
real_start=pv.Reader._start;real_stop=pv.Reader._stop
class Pipe:
 def __init__(self,raw):self.raw=raw
 def read(self,n):
  data=self.raw.read(n);stats['bytes_read']+=len(data);return data
 def __getattr__(self,name):return getattr(self.raw,name)
def start(self):
 result=real_start(self);stats['starts']+=1;self.process.stdout=Pipe(self.process.stdout);return result
def stop(self):
 p=self.process;result=real_stop(self)
 if p is not None:
  times=[W.FILETIME()for _ in range(4)];fn=C.windll.kernel32.GetProcessTimes;fn.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)]
  if fn(W.HANDLE(int(p._handle)),*[C.byref(x)for x in times]):stats['decoder_cpu_seconds']+=sum((x.dwHighDateTime*2**32+x.dwLowDateTime)/1e7 for x in times[2:])
 return result
pv.Reader._start=start;pv.Reader._stop=stop
@scoped_decode
@pv.endpoint_frames
def run(manifest,video):
 try:
  for e in events:
   action,rid=e[:2]
   if action=='open':
    assert rid not in readers;readers[rid]=pv.Reader(video,cv2)
   elif action=='read':
    image=readers[rid].read_view(e[2]);assert sha(image.tobytes())==e[3],(role,rid,e[2]);assert not image.flags.writeable;stats['reads']+=1
   elif action=='close':readers.pop(rid).close()
   scope=pv._endpoints.get()
   if scope:stats['peak_cache_bytes']=max(stats['peak_cache_bytes'],scope['bytes']);assert scope['bytes']<=64*1024**2
  assert not readers
 finally:
  for r in readers.values():r.close()
t=time.perf_counter();ct=time.process_time();run({},P/'inputs'/f'{cid}.mp4');stats.update(passed=True,role=role,clip=cid,seconds=time.perf_counter()-t,parent_cpu_seconds=time.process_time()-ct);stats['combined_pixel_decoder_cpu_seconds']=stats['parent_cpu_seconds']+stats['decoder_cpu_seconds'];(P/'evidence'/f'decode-{tag}.json').write_text(json.dumps(stats,indent=2));print(json.dumps(stats))

