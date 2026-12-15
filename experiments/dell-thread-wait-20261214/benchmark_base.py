"""BlinkDRS private Dell concurrency benchmark 1.0.0, 2026-12-05.
No transport, job claims, live catalog writes, or recognition changes.
"""
import os,sys,json,time,hashlib,shutil,subprocess,traceback,threading,zipfile,ctypes,math
from pathlib import Path
from urllib.request import urlopen

PACKAGE=Path(__file__).resolve().parent
RUNTIME=Path(os.environ.get('LOCALAPPDATA',''))/'BlinkDRS/DellBenchmark/runtime'
ROOT=RUNTIME.parent/'clip-benchmark-20261205'
URL='http://192.168.0.124:8000/api/v1/'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def save(p,value):
 p=Path(p);s=p.with_suffix(p.suffix+'.partial');s.write_text(json.dumps(value,indent=2));os.replace(s,p)
def setup_paths():
 sys.path[:0]=[str(PACKAGE/'overlay')]+[str(RUNTIME/x)for x in ('lib','http','source')]
def settings():
 cfg=json.loads((PACKAGE/'recognition-settings.json').read_text(encoding='utf-8-sig'))
 from pc_helper_background import route_environment,review_pilot_environment
 os.environ.update(route_environment(cfg));os.environ.update(review_pilot_environment(cfg))
 os.environ.update(BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS='1',
  OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
  BLINK_SOURCE_FFMPEG=str(RUNTIME/'ffmpeg/ffmpeg.exe'),BLINK_POSSIBLE_ID_ZOOM='0',
  BLINK_SHADOW_ADJUSTMENT='0',BLINK_MOTION_PRESENCE_DISCOVERY='0')
 return cfg
def worker(specpath):
 setup_paths();cfg=settings();spec=json.loads(Path(specpath).read_text());run=Path(spec['run']);start=time.monotonic()
 try:
  from identity_models import LocalModels
  from cat_proposals import CatProposalDetector,MODEL_FILE
  from pc_helper_client import analyze
  from pc_helper_wire import decode
  models=LocalModels(RUNTIME/'models');models.cat_proposal_detector=CatProposalDetector(models.cv2,RUNTIME/'source/ai-models'/MODEL_FILE)
  loaded=time.monotonic()-start
  save(run/'worker-ready.json',dict(pid=os.getpid(),model_load_seconds=loaded,torch_threads=models.torch.get_num_threads(),opencv_threads=models.cv2.getNumThreads()))
  def checkpoint():
   if(ROOT/'STOP').exists():raise RuntimeError('Benchmark stopped by safety monitor or operator')
   if time.monotonic()-start>14400:raise TimeoutError('Worker four-hour limit')
  for index,row in enumerate(spec['clips']):
   cid=row['catalog_id'];case=run/str(cid);case.mkdir();t=time.monotonic()
   manifest=json.loads((ROOT/'corpus/inputs'/str(cid)/'manifest.json').read_text());video=ROOT/'corpus/inputs'/str(cid)/'video.mp4'
   references=case/'references.sqlite';shutil.copyfile(ROOT/'corpus'/row['references'],references)
   save(run/'progress.json',dict(catalog_id=cid,state='analyzing',index=index,utc=time.time()))
   try:
    checkpoint();infer=time.monotonic()
    data=analyze(manifest,video,references,models,case/'variants.sqlite',checkpoint)
    inference_seconds=time.monotonic()-infer
    (case/'packet.json').write_bytes(data);parsed,observations=decode(data)
    result=dict(passed=True,catalog_id=cid,inference_seconds=inference_seconds,total_seconds=time.monotonic()-t,
     packet_sha256=hashlib.sha256(data).hexdigest(),observations=len(observations),
     subject_types=[o.get('subject_type') for o in observations],first_in_worker=index==0)
    save(case/'result.json',result);print(json.dumps(result),flush=True)
   finally:
    # Delete only derived copies belonging to this benchmark case, never originals.
    for n in ('references.sqlite','references.sqlite-wal','references.sqlite-shm','variants.sqlite','variants.sqlite-wal','variants.sqlite-shm'):
     f=case/n
     if f.exists():f.unlink()
  save(run/'worker-result.json',dict(passed=True,elapsed_seconds=time.monotonic()-start))
 except BaseException:
  save(run/'worker-result.json',dict(passed=False,error=traceback.format_exc(),elapsed_seconds=time.monotonic()-start));raise

class MEMORY(ctypes.Structure):
 _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(x,ctypes.c_ulonglong)for x in ('total_physical','available_physical','total_page','available_page','total_virtual','available_virtual','extended')]
class PROCESS_MEMORY(ctypes.Structure):
 _fields_=[('cb',ctypes.c_ulong),('faults',ctypes.c_ulong)]+[(x,ctypes.c_size_t)for x in ('peak_working_set','working_set','peak_paged','paged','peak_nonpaged','nonpaged','pagefile','peak_pagefile','private')]
def metrics(children):
 k=ctypes.WinDLL('kernel32',use_last_error=True);p=ctypes.WinDLL('psapi',use_last_error=True)
 k.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong];k.OpenProcess.restype=ctypes.c_void_p
 k.CloseHandle.argtypes=[ctypes.c_void_p];p.GetProcessMemoryInfo.argtypes=[ctypes.c_void_p,ctypes.POINTER(PROCESS_MEMORY),ctypes.c_ulong]
 mem=MEMORY();mem.length=ctypes.sizeof(mem);k.GlobalMemoryStatusEx(ctypes.byref(mem))
 values=[]
 for child in children:
  h=k.OpenProcess(0x1000|0x10,False,child.pid)
  if h:
   try:
    info=PROCESS_MEMORY();info.cb=ctypes.sizeof(info)
    if p.GetProcessMemoryInfo(h,ctypes.byref(info),info.cb):values.append(dict(pid=child.pid,rss=info.working_set,private_bytes=info.private,page_fault_count=info.faults))
   finally:k.CloseHandle(h)
 return dict(available_physical=mem.available_physical,memory_load_percent=mem.load,workers=values)

def main():
 if os.environ.get('COMPUTERNAME','').upper()!='DRS01_SVR':raise RuntimeError('Run only on Dell DRS01_SVR')
 check=json.loads((RUNTIME.parent/'Dell-Runtime-Check.json').read_text());assert check['passed']
 receipt=json.loads((PACKAGE/'corpus-receipt.json').read_text());assert sha(PACKAGE/'private-corpus.zip')==receipt['sha256']
 ROOT.mkdir(exist_ok=False);corpus=ROOT/'corpus';corpus.mkdir()
 with zipfile.ZipFile(PACKAGE/'private-corpus.zip')as z:
  for n in z.namelist():
   if not(corpus/n).resolve().is_relative_to(corpus.resolve()):raise ValueError('Invalid corpus path')
  z.extractall(corpus)
 manifest=json.loads((corpus/'corpus.json').read_text())
 for n,digest in manifest['files'].items():assert sha(corpus/n)==digest,n
 setup_paths();cfg=settings()
 for n,digest in cfg['source_sha256'].items():assert sha(RUNTIME/'source'/n)==digest,n
 for field,folder in [('asset_sha256','models'),('route_asset_sha256','source/ai-models')]:
  for n,digest in cfg[field].items():assert sha(RUNTIME/folder/n)==digest,n
 assert sha(RUNTIME/'ffmpeg/ffmpeg.exe')==cfg['renderer_sha256']
 started=time.time();state={'version':'1.0.0','state':'running','started_utc':started,'trials':[],
  'scope':'Dell inference/evidence only. Private Pi replay/scoring and live turnaround require separate validation.',
  'threads_per_worker':{'torch':1,'opencv':1,'proposal':1},'corpus_sha256':receipt['sha256'],
  'live_job_claims':False,'live_catalog_writes':False,'settings_sha256':sha(PACKAGE/'recognition-settings.json')}
 save(ROOT/'status.json',state);stop=threading.Event();active={'trial':'baseline','children':[]};samples=[]
 def monitor():
  while not stop.is_set():
   for endpoint in ('health','clips?limit=10','liveview/status','liveview/recording'):
    t=time.perf_counter();error=None
    try:
     with urlopen(URL+endpoint,timeout=3)as r:value=json.load(r)
    except Exception as exc:error=repr(exc)
    row=dict(utc=time.time(),trial=active['trial'],endpoint=endpoint,seconds=time.perf_counter()-t,error=error);samples.append(row)
    with(ROOT/'controller.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
   try:
    m=metrics(active['children']);m.update(utc=time.time(),trial=active['trial'])
    with(ROOT/'resources.jsonl').open('a')as f:f.write(json.dumps(m)+'\n')
    if m['available_physical']<2*1024**3:(ROOT/'STOP').write_text('Available memory below 2 GiB')
   except Exception as exc:
    with(ROOT/'monitor-errors.txt').open('a')as f:f.write(repr(exc)+'\n')
   last=samples[-12:]
   if len(last)==12 and sum(bool(r['error'])or r['seconds']>2 for r in last)>=3:
    (ROOT/'STOP').write_text('Repeated controller errors or responses above two seconds')
   stop.wait(5)
 thread=threading.Thread(target=monitor,daemon=True);thread.start();children=[]
 try:
  print('Collecting 30-second controller baseline...',flush=True);time.sleep(30)
  baselines={}
  for count in (1,2,3):
   if(ROOT/'STOP').exists():raise RuntimeError((ROOT/'STOP').read_text())
   trial=ROOT/f'workers-{count}';trial.mkdir();active['trial']=f'workers-{count}';children=[];logs=[]
   t=time.monotonic();print(f'Starting {count} worker(s), six fixed clips...',flush=True)
   for slot in range(count):
    run=trial/f'slot-{slot+1}';run.mkdir();spec=run/'spec.json'
    save(spec,dict(run=str(run),clips=manifest['clips'][slot::count]))
    log=(run/'console.log').open('w');logs.append(log)
    child=subprocess.Popen([str(RUNTIME/'python/python.exe'),'-B',str(__file__),'--worker',str(spec)],stdout=log,stderr=subprocess.STDOUT,creationflags=0x08000000)
    children.append(child)
   active['children']=children
   while any(c.poll()is None for c in children):
    if(ROOT/'STOP').exists():raise RuntimeError((ROOT/'STOP').read_text())
    if time.time()-started>14400:raise TimeoutError('Four-hour benchmark deadline')
    if any(c.poll()not in (None,0)for c in children):raise RuntimeError('A private worker failed; inspect its console.log')
    time.sleep(2)
   elapsed=time.monotonic()-t
   for log in logs:log.close()
   if any(c.returncode!=0 for c in children):raise RuntimeError('Private worker failed')
   results=[json.loads(f.read_text())for f in trial.glob('slot-*/*/result.json')]
   assert len(results)==6 and all(r['passed']for r in results)
   consistency=[]
   for r in results:
    cid=r['catalog_id']
    if count==1:baselines[cid]=r['packet_sha256']
    consistency.append(dict(catalog_id=cid,packet_exact_match=r['packet_sha256']==baselines[cid]))
   record=dict(workers=count,completed=len(results),elapsed_seconds=elapsed,clips_per_hour=len(results)*3600/elapsed,
    results=results,recognition_packet_consistency=consistency)
   state['trials'].append(record);save(ROOT/'status.json',state)
   print(f'Completed {count} worker(s): {record["clips_per_hour"]:.2f} private clips/hour',flush=True)
   if not all(r['packet_exact_match']for r in consistency):raise RuntimeError('Recognition evidence differs from one-worker baseline; stop for investigation')
   active.update(trial='between-trials',children=[]);time.sleep(15)
  state['state']='complete'
 except BaseException:
  state.update(state='stopped',error=traceback.format_exc());print(state['error'],flush=True)
 finally:
  (ROOT/'STOP').touch(exist_ok=True)
  for c in children:
   if c.poll()is None:
    try:c.wait(timeout=30)
    except subprocess.TimeoutExpired:
     # Only the owned benchmark process tree, never production helpers.
     subprocess.run(['taskkill.exe','/PID',str(c.pid),'/T','/F'],capture_output=True,creationflags=0x08000000)
  active.update(trial='postflight',children=[]);time.sleep(15);stop.set();thread.join(timeout=20)
  state['ended_utc']=time.time();state['controller']={}
  for trial in sorted({s['trial']for s in samples}):
   rows=[s for s in samples if s['trial']==trial];v=sorted(s['seconds']for s in rows)
   state['controller'][trial]=dict(requests=len(rows),errors=sum(s['error']is not None for s in rows),p95_seconds=v[math.ceil(.95*len(v))-1],max_seconds=max(v))
  save(ROOT/'status.json',state)
  with zipfile.ZipFile(PACKAGE/'Dell-Benchmark-Results.zip','w',compression=zipfile.ZIP_DEFLATED)as z:
   for f in ROOT.rglob('*'):
    if f.is_file()and f.suffix in ('.json','.jsonl','.log','.txt')and not f.is_relative_to(corpus):z.write(f,f.relative_to(ROOT).as_posix())
  print('Results saved to '+str(PACKAGE/'Dell-Benchmark-Results.zip'),flush=True)
 if state['state']!='complete':raise SystemExit(1)
if __name__=='__main__':
 if len(sys.argv)==3 and sys.argv[1]=='--worker':worker(sys.argv[2])
 else:main()
