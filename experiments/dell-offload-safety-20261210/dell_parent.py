"""Dell capability qualification1.0.1,2026-12-10. No live claims or commits."""
from pathlib import Path
from urllib.request import urlopen
import os,sys,json,time,subprocess,traceback,hashlib,ctypes,msvcrt
from ctypes import wintypes as w
from private_job import Job,selftest,available_memory
P=Path(__file__).resolve().parent;R=P.parent/'runtime';D=P.parent.parent/'DellAnalyzer';OWNER='Dell capability qualification20261210';started=time.time();job=None;child=None
k=ctypes.WinDLL('kernel32',use_last_error=True);k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p,w.DWORD,w.DWORD,w.HANDLE];k.CreateFileW.restype=w.HANDLE;k.CloseHandle.argtypes=[w.HANDLE]
def read(path):
 h=k.CreateFileW(str(path),0x80000000,7,None,3,0x80,None)
 if h==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
 try:fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
 except BaseException:k.CloseHandle(h);raise
 with os.fdopen(fd,'rb')as stream:return json.loads(stream.read(1048576).decode('utf-8-sig'))
def sha(path):
 h=hashlib.sha256()
 with path.open('rb')as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def save(n,v):
 t=P/(n+'.partial');t.write_text(json.dumps(v,indent=2));until=time.monotonic()+5
 while True:
  try:t.replace(P/n);return
  except PermissionError:
   if time.monotonic()>until:raise
   time.sleep(.1)
def grant():
 if time.time()-started>7200:raise TimeoutError('Bounded shadow session deadline')
 if(P/'STOP').exists():raise RuntimeError('Owned shadow stop requested')
 v=read(P/'RUN.json');assert v['owner']==OWNER and v['expires_utc']>time.time()+5;return v
def health():
 row=dict(utc=time.time(),available_bytes=available_memory(),api={})
 if row['available_bytes']<3*1024**3:raise RuntimeError('Shadow reserve guard; production left untouched')
 cfg=read(D/'config.json');status=read(D/'data/status.json');assert cfg['enabled']and cfg['max_slots']==3 and status['state']=='running'and len(status['slots'])==3 and all(s['alive']for s in status['slots'].values())and time.time()-status['updated_at']<30,'Production helpers not healthy'
 for ep in('health','liveview/status','liveview/recording','clips?limit=20'):
  t=time.monotonic()
  with urlopen('http://192.168.0.124:8000/api/v1/'+ep,timeout=2)as response:v=json.load(response)
  row['api'][ep]=time.monotonic()-t
  if row['api'][ep]>1.5 or(ep=='health'and v.get('status')!='ok'):raise RuntimeError('Controller response guard')
  if(ep=='liveview/status'and v.get('active'))or(ep=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Live View/recording priority')
 if job:row['job']=job.info()
 with(P/'samples.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
try:
 assert os.environ.get('COMPUTERNAME','').upper()=='DRS01_SVR';assert not(P/'completed.json').exists()
 print('Checking sealed shadow fixtures and native resource limits...',flush=True)
 for name,h in json.loads((P/'package-hashes.json').read_text()).items():
  path=(P/name).resolve();assert path.is_relative_to(P.resolve())and sha(path)==h,'Shadow package mismatch: '+name
 old=P.parent/'shadow-verifier-20261210'
 assert read(old/'status.json')['state']=='complete'and read(old/'RUN.json')['expires_utc']==0
 for name,h in json.loads((P/'fixture-hashes.json').read_text()).items():
  path=(old/'fixture'/name).resolve();assert path.is_relative_to((old/'fixture').resolve())and sha(path)==h,'Frozen fixture changed'
 expected=json.loads((P/'expected-runtime.json').read_text())
 for name,h in expected['source'].items():assert sha(R/'source'/name)==h,'Production source changed'
 assert sha(R/'ffmpeg/ffmpeg.exe')==expected['renderer_sha256'];save('job-selftest.json',selftest())
 subprocess.run([sys.executable,'-B',str(P/'test_shadow_reporting.py')],check=True,creationflags=0x08004000)
 subprocess.run([sys.executable,'-B',str(P/'comparison_case.py'),'baseline','--selftest'],check=True,creationflags=0x08004000)
 save('status.json',dict(state='waiting_for_sage',utc=time.time(),production_unchanged=True));print('Capability verifier ready. Waiting for Sage.',flush=True)
 while True:
  try:grant();break
  except(OSError,ValueError,AssertionError):
   if time.time()-started>7200:raise TimeoutError('No private start grant')
   time.sleep(2)
 cases=json.loads((P/'cases.json').read_text());assert len(cases)==4;(P/'gates').mkdir(exist_ok=True);(P/'logs').mkdir(exist_ok=True);runs=[]
 for row in cases:
  grant();health();cid=row['catalog_id'];run='dell-capability-'+str(cid);gate=P/'gates'/(run+'.json');job=Job();save('status.json',dict(state='running',run=run,completed=len(runs),utc=time.time(),job=job.info()))
  with(P/'logs'/(run+'.txt')).open('w')as log:
   child=subprocess.Popen([sys.executable,'-B',str(P/'comparison_case.py'),'baseline',str(cid),run],env=dict(os.environ,BLINK_PRIVATE_FIXTURE_ROOT=str(P.parent/'shadow-verifier-20261210/fixture'),BLINK_PRIVATE_JOB_GATE=str(gate)),stdout=log,stderr=subprocess.STDOUT,creationflags=0x08004000);job.assign(child);gate.write_text(json.dumps(dict(pid=child.pid,job_assigned=True,expires=time.time()+25)));trial=time.time()
   while child.poll()is None:
    grant();health()
    if time.time()-trial>900:raise TimeoutError('Private case deadline')
    time.sleep(4)
   code=child.returncode;child=None;limits=job.info();job.close();job=None;assert code==0,'Shadow case failed:'+str(cid)
  result=json.loads((P/'runs'/run/'result.json').read_text());assert result['passed'];runs.append(dict(catalog_id=cid,run=run,limits=limits));save('progress.json',dict(completed=runs,utc=time.time()))
 save('completed.json',dict(passed=True,cases=runs,utc=time.time(),production_unchanged=True));save('status.json',dict(state='complete',utc=time.time()));print('Capability qualification complete. Pi retains final acceptance.',flush=True)
except BaseException as e:
 save('error.json',dict(error=repr(e),traceback=traceback.format_exc(),utc=time.time()));save('status.json',dict(state='stopped',error=repr(e),utc=time.time()));print('Private shadow stopped; production remains unchanged. '+str(e),flush=True)
finally:
 if job:job.close()
 if child and child.poll()is None:
  try:child.wait(timeout=5)
  except subprocess.TimeoutExpired:child.terminate();child.wait(timeout=5)
