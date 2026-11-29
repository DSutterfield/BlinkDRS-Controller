from pathlib import Path
import os,sys,json,time,shutil,uuid,tempfile,gc,hashlib
P=Path(__file__).resolve().parent;rid,role,slot=sys.argv[1:4];slot=int(slot);clips=list(map(int,sys.argv[4:]));S=P/role;D=P/'rounds'/rid/str(slot);D.mkdir(parents=True,exist_ok=False);tempfile.tempdir=str(P/'run-temp');cfg=json.loads((P/'config.json').read_text());V=Path('C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper/versions/1.0.0');sys.path[:0]=[str(S),*cfg['libraries'],str(V/'vendor')]
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',BLINK_POSSIBLE_ID_ZOOM='0',BLINK_SHADOW_ADJUSTMENT='0',BLINK_MOTION_PRESENCE_DISCOVERY='0')
from pc_helper_background import background_priority,route_environment,review_pilot_environment,VERSION
os.environ.update(route_environment(cfg));os.environ.update(review_pilot_environment(cfg));os.environ['BLINK_SOURCE_FFMPEG']=cfg['source_ffmpeg'];background_priority()
from pc_helper_wire import sha,decode,canonical
from pc_helper_client import run_one
from identity_models import LocalModels
from cat_proposals import CatProposalDetector,MODEL_FILE
for n,h in json.loads((P/(role+'-manifest.json')).read_text()).items():assert sha((S/n).read_bytes())==h,n
import portable_video as pv
trace=[];reader_ids={};next_reader=[0];decoder_cpu=[0.];decoder_stats=dict(bytes_read=0,planned_starts=0,linear_starts=0,unplanned_fallbacks=0)
real_init=pv.Reader.__init__;real_read=pv.Reader._read;real_close=pv.Reader.close;real_start=pv.Reader._start;real_stop=pv.Reader._stop
def init(self,*a,**k):
 real_init(self,*a,**k);self._test_trace_id=next_reader[0];next_reader[0]+=1;trace.append(['open',self._test_trace_id])
def read(self,index):
 planned=getattr(self,'_plan',None)
 result=real_read(self,index)
 if planned is not None and getattr(self,'_plan',None)is None:decoder_stats['unplanned_fallbacks']+=1
 trace.append(['read',self._test_trace_id,index]);return result
def close(self):
 trace.append(['close',getattr(self,'_test_trace_id',-1)]);return real_close(self)
class Pipe:
 def __init__(self,p):self.raw=p
 def read(self,n):
  b=self.raw.read(n);decoder_stats['bytes_read']+=len(b);return b
 def __getattr__(self,n):return getattr(self.raw,n)
def start(self):
 result=real_start(self);self.process.stdout=Pipe(self.process.stdout);decoder_stats['planned_starts'if getattr(self,'_plan',None)is not None else'linear_starts']+=1;return result

def stop(self):
 p=self.process;result=real_stop(self)
 if p is not None:
  import ctypes as C
  from ctypes import wintypes as W
  times=[W.FILETIME()for _ in range(4)];fn=C.windll.kernel32.GetProcessTimes;fn.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)]
  if fn(W.HANDLE(int(p._handle)),*[C.byref(x)for x in times]):decoder_cpu[0]+=sum((x.dwHighDateTime*2**32+x.dwLowDateTime)/1e7 for x in times[2:])
 return result
pv.Reader.__init__=init;pv.Reader._read=read;pv.Reader.close=close;pv.Reader._stop=stop;pv.Reader._start=start
model=LocalModels(cfg['models']);model.cat_proposal_detector=CatProposalDetector(model.cv2,S/'ai-models'/MODEL_FILE);assert model.torch.get_num_threads()==2 and model.cv2.getNumThreads()==3
assert model.ssd_inference_mode=='compiled-fp32-v1'and model.cat_proposal_detector.backend=='ort';assert all(os.environ.get(k)=='0'for k in('BLINK_POSSIBLE_ID_ZOOM','BLINK_SHADOW_ADJUSTMENT','BLINK_MOTION_PRESENCE_DISCOVERY'))
shutil.copy2(P/'variants-seed.sqlite',D/'variants.sqlite')
def write(name,value):
 f=D/name;t=f.with_suffix('.partial');t.write_text(json.dumps(value,indent=2));os.replace(t,f)
pending=iter(clips);active={};uploaded={};last=0
class PrivateTransport:
 def rpc(self,r):
  action=r['action']
  if action=='claim':
   cid=next(pending,None)
   if cid is None:return None
   m=json.loads((P/'inputs'/f'{cid}-manifest.json').read_text());m['token']=uuid.uuid4().hex;active[m['token']]=m;return m
  m=active[r['token']]
  if action=='heartbeat':return dict(status='leased',local_only=True)
  if action=='release':raise AssertionError(('Private job released',r.get('message')))
  if action=='commit':
   raw=uploaded[r['token']].read_bytes();assert sha(raw)==r['sha256'];packet,rows=decode(raw);assert packet['token']==m['token']and packet['video_sha256']==m['video_sha256'];assert packet['manifest_sha256']==sha(canonical(m));assert packet.get('route_evidence');return dict(status='accepted',local_only=True,source_validation_pending=True)
  raise ValueError(action)
 def download(self,name,path):
  _,token,file=name.split('/');m=active[token];shutil.copyfile(P/'inputs'/(f"{m['catalog_id']}.mp4"if file=='video.mp4'else'references.sqlite'),path)
 def upload(self,path,name):uploaded[Path(name).stem]=Path(path)
write('ready.json',dict(pid=os.getpid(),slot=slot,role=role,version=VERSION,torch_threads=2,cv_threads=3,proposal_backend='ort',utc=time.time()))
deadline=time.monotonic()+300
while not(D.parent/'go.json').exists():
 if time.monotonic()>deadline:raise TimeoutError('Three-slot ready barrier')
 time.sleep(.1)
t=PrivateTransport();started=time.monotonic();cpu0=time.process_time();completed=[]
for i,cid in enumerate(clips):
 write('current.json',dict(catalog_id=cid,index=i,started=time.time(),completed=len(completed)))
 a=time.time();ct=time.process_time();r=run_one(t,model,D,cfg['contract'],f'offline-{rid}-{slot}',heartbeat_interval=10);assert r and r['catalog_id']==cid
 raw=uploaded[r['token']].read_bytes();out=D/f'{i}-{cid}-packet.json';out.write_bytes(raw)
 row=dict(catalog_id=cid,index=i,slot=slot,started=a,finished=time.time(),seconds=r['seconds'],cpu_seconds=time.process_time()-ct,packet=str(out),packet_sha256=sha(raw),receipt=r['receipt']);completed.append(row);write('completed.json',completed);gc.collect()
(D/'decode-trace.json').write_text(json.dumps(trace));(D/'decoder-cpu.json').write_text(json.dumps(dict(cpu_seconds=decoder_cpu[0],**decoder_stats)))
write('finished.json',dict(passed=True,role=role,slot=slot,seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu0,results=completed,preprocess_stats=getattr(model.detector,'_ssd_preprocess_stats',{})))

