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

# Prototype only: the caller supplies its complete exact frame schedule.
# Source integrity is still inventoried over the entire video by Reader.__init__.
import numpy as np

def planned_start(self):
 self.errors=pv.tempfile.TemporaryFile()
 groups=[]
 for i in self.plan:
  if groups and i==groups[-1][-1]+1:groups[-1].append(i)
  else:groups.append([i])
 selector='+'.join((r'between(n\,'+str(g[0])+r'\,'+str(g[-1])+')')if len(g)>1 else(r'eq(n\,'+str(g[0])+')')for g in groups)
 command=[self.executable,'-v','error','-nostdin','-cpuflags','0','-threads','1','-flags','+bitexact','-err_detect','explode','-fflags','+discardcorrupt','-guess_layout_max','0','-an','-i',self.path,'-map','0:v:0','-vf','select='+selector+',scale=iw:ih:flags=accurate_rnd+bitexact','-fps_mode','passthrough','-pix_fmt','bgr24','-f','rawvideo','-']
 self.process=pv.subprocess.Popen(command,stdin=pv.subprocess.DEVNULL,stdout=pv.subprocess.PIPE,stderr=self.errors,creationflags=0x08000000 if os.name=='nt'else 0);self.process.stdout=Pipe(self.process.stdout);stats['starts']+=1;self.next_plan=0;self.last_requested=-1;self.last_frame=None

def planned_read(self,index):
 if type(index)is not int or not 0<=index<self.health.usable_frames or index not in self.plan:raise ValueError('Unplanned source frame')
 scope=pv.endpoint_scope(self)
 if scope is not None and index in scope['frames']:return np.frombuffer(scope['frames'][index],dtype=np.uint8).reshape(self.height,self.width,3)
 if self.last_frame is not None and index==self.last_requested:return self.last_frame
 if self.process is None:self._start()
 elif index<self.last_requested:self._stop();self._start()
 endpoint=min(self.health.usable_frames-1,round(self.capture.get(self.cv2.CAP_PROP_FPS)*8));size=self.width*self.height*3
 while self.next_plan<len(self.plan)and self.plan[self.next_plan]<=index:
  at=self.plan[self.next_plan];pixels=self.process.stdout.read(size)
  if len(pixels)!=size:
   self.errors.seek(0);raise ValueError(('Incomplete planned source frame',index,at,self.errors.read().decode(errors='replace')[-1500:]))
  if scope is not None and at in(0,endpoint)and at not in scope['frames']and scope['bytes']+len(pixels)<=64*1024**2:scope['frames'][at]=pixels;scope['bytes']+=len(pixels)
  self.next_plan+=1
 self.last_requested=index;self.last_frame=np.frombuffer(pixels,dtype=np.uint8).reshape(self.height,self.width,3);return self.last_frame
pv.Reader._start=planned_start;pv.Reader._read=planned_read

@scoped_decode
@pv.endpoint_frames
def run(manifest,video):
 try:
  for e in events:
   action,rid=e[:2]
   if action=='open':
    assert rid not in readers;readers[rid]=pv.Reader(video,cv2);readers[rid].plan=sorted({e[2]for e in events if e[0]=='read'and e[1]==rid}|{0,min(readers[rid].health.usable_frames-1,round(readers[rid].capture.get(cv2.CAP_PROP_FPS)*8))})
   elif action=='read':
    image=readers[rid].read_view(e[2]);assert sha(image.tobytes())==e[3],(role,rid,e[2]);assert not image.flags.writeable;stats['reads']+=1
   elif action=='close':readers.pop(rid).close()
   scope=pv._endpoints.get()
   if scope:stats['peak_cache_bytes']=max(stats['peak_cache_bytes'],scope['bytes']);assert scope['bytes']<=64*1024**2
  assert not readers
 finally:
  for r in readers.values():r.close()
t=time.perf_counter();ct=time.process_time();run({},P/'inputs'/f'{cid}.mp4');stats.update(passed=True,role=role,clip=cid,seconds=time.perf_counter()-t,parent_cpu_seconds=time.process_time()-ct);stats['combined_pixel_decoder_cpu_seconds']=stats['parent_cpu_seconds']+stats['decoder_cpu_seconds'];(P/'evidence'/f'decode-{tag}.json').write_text(json.dumps(stats,indent=2));print(json.dumps(stats))

