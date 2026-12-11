"""One-shot private Dell verifier1.0.0,2026-12-10; no live claims or commits."""
from pathlib import Path
import os,sys,json,time,subprocess,hashlib,traceback,ctypes
from urllib.request import urlopen
from private_job import Job,available_memory,selftest
P=Path(__file__).resolve().parent;R=P.parent/'runtime';OWNER='Dell private verifier20261210';child=None;job=None;began=time.time();active_ids=[]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def save(n,v):
 tmp=P/(n+'.partial');tmp.write_text(json.dumps(v,indent=2));tmp.replace(P/n)
def grant():
 if(P/'STOP').exists():raise RuntimeError('Private verifier stopped by operator')
 v=json.loads((P/'RUN.json').read_text());assert v['owner']==OWNER and v['expires_utc']>time.time()+5
 return v
def health():
 row={'utc':time.time(),'api':{},'available_bytes':available_memory()}
 if row['available_bytes']<2*1024**3:raise RuntimeError('Dell memory reserve guard')
 for ep in('health','liveview/status','liveview/recording','clips?limit=20'):
  t=time.monotonic()
  with urlopen('http://192.168.0.124:8000/api/v1/'+ep,timeout=2)as r:v=json.load(r)
  row['api'][ep]=time.monotonic()-t
  if row['api'][ep]>1.5 or(ep=='health'and v.get('status')!='ok'):raise RuntimeError('Controller response guard')
  if(ep=='liveview/status'and v.get('active'))or(ep=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Live View/recording priority')
 if job:row['job']=job.info()
 with(P/'samples.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
 return row
try:
 assert os.environ.get('COMPUTERNAME','').upper()=='DRS01_SVR','Run on Dell DRS01_SVR'
 assert not(P/'completed.json').exists(),'One-shot test already completed'
 print('Checking private verifier package and frozen fixtures...',flush=True)
 pins=json.loads((P/'package-hashes.json').read_text())
 for n,h in pins.items():
  path=(P/n).resolve();assert path.is_relative_to(P.resolve())and sha(path)==h,'Private package hash mismatch: '+n
 expected=json.loads((P/'expected-runtime.json').read_text())
 for n,h in expected['source'].items():assert sha(R/'source'/n)==h,'Installed source changed'
 assert sha(R/'ffmpeg/ffmpeg.exe')==expected['renderer_sha256']
 proof=selftest();save('job-selftest.json',proof)
 for mode in('baseline','candidate'):
  v=subprocess.run([sys.executable,'-B',str(P/'comparison_case.py'),mode,'--selftest'],capture_output=True,text=True,timeout=60,creationflags=0x08004000);assert v.returncode==0,v.stdout+v.stderr
 save('status.json',{'state':'waiting_for_sage','utc':time.time(),'job_selftest_passed':True,'production_unchanged':True});print('Private verifier ready. Waiting for Sage.',flush=True)
 while True:
  try:grant();break
  except (OSError,ValueError,AssertionError):
   if time.time()-began>7200:raise TimeoutError('No private start grant; production unchanged')
   time.sleep(2)
 phases=grant().get('phases',['loaded']);assert phases in(['loaded'],['idle','loaded'])
 health();save('status.json',{'state':'running','utc':time.time(),'production_workers':3})
 (P/'gates').mkdir(exist_ok=True);(P/'logs').mkdir(exist_ok=True)
 for phase in phases:
  save('status.json',{'state':'waiting_for_phase','phase':phase,'utc':time.time()})
  while grant().get('phase')!=phase:
   if time.time()-began>7200:raise TimeoutError('Private phase deadline')
   time.sleep(2)
  for mode,cid in(('baseline',43027),('baseline',43028),('candidate',43027),('candidate',43028)):
   grant();health();runid='dell-'+phase+'-'+mode+'-'+str(cid);gate=P/'gates'/(runid+'.json');job=Job()
   save('status.json',{'state':'running','phase':phase,'run':runid,'utc':time.time(),'job':job.info(),'production_workers':3})
   with(P/'logs'/(runid+'.txt')).open('w')as log:
    child=subprocess.Popen([sys.executable,'-B',str(P/'comparison_case.py'),mode,str(cid),runid],env=dict(os.environ,BLINK_PRIVATE_FIXTURE_ROOT=str(P/'fixture'),BLINK_PRIVATE_JOB_GATE=str(gate)),stdout=log,stderr=subprocess.STDOUT,creationflags=0x08004000)
    job.assign(child);gate.write_text(json.dumps({'pid':child.pid,'job_assigned':True,'expires':time.time()+25}));trial=time.time()
    while child.poll()is None:
     grant();health()
     if time.time()-trial>900:raise TimeoutError('Private verifier case deadline')
     time.sleep(4)
    code=child.returncode;child=None;limits=job.info();job.close();job=None;assert code==0,'Private case failed: '+runid
   result=json.loads((P/'runs'/runid/'result.json').read_text());assert result['passed'];active_ids.append(runid);save('latest-case.json',{'run':runid,'limits':limits,'passed':True})
 save('completed.json',{'passed':True,'runs':active_ids,'utc':time.time(),'production_unchanged':True});save('status.json',{'state':'complete','utc':time.time(),'production_unchanged':True});print('Private verifier comparison complete. Production is unchanged.',flush=True)
except BaseException as e:
 save('error.json',{'error':repr(e),'traceback':traceback.format_exc(),'utc':time.time(),'production_unchanged':True});save('status.json',{'state':'stopped','error':repr(e),'utc':time.time()});print('Private verifier stopped; evidence retained. '+str(e),flush=True)
finally:
 if job:job.close()
 if child and child.poll()is None:
  try:child.wait(timeout=5)
  except subprocess.TimeoutExpired:child.terminate();child.wait(timeout=5)
