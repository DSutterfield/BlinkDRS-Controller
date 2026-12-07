"""One-thread paired private optimization tests 1.0.3, 2026-12-06."""
from pathlib import Path
import json,time,os,sys,subprocess,signal,sqlite3,hashlib,traceback,math,shutil
from urllib.request import urlopen
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-opt-20261206-v4');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');MARKER=H/'claims-paused';TEXT='BlinkDRS private one-thread optimization 20261206-v4\n'
def save(name,v):
 q=P/name;t=q.with_suffix('.partial');t.write_text(json.dumps(v,indent=2));t.replace(q)
def release():
 if MARKER.exists()and MARKER.read_text()==TEXT:MARKER.unlink()
if sys.argv[1:]==['--cleanup']:
 release();save('cleanup.json',dict(utc=time.time()));raise SystemExit(0)
sys.path.insert(0,'/home/dan/BlinkDRS-Controller')
from pi_standby_supervisor import memory_budget
cfg=json.loads((H/'config.json').read_text());results=[];samples=[];comparisons=[];child=None;state=dict(state='preflight',started_utc=time.time());bad=0
def check():
 global bad
 for ep in('health','clips?limit=10','liveview/status','liveview/recording'):
  t=time.perf_counter();error=None
  try:
   with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
   if ep=='liveview/status'and v.get('active'):raise RuntimeError('Live View takes priority')
   if ep=='liveview/recording'and v.get('state')not in('idle','saved'):raise RuntimeError('Recording takes priority')
  except Exception as exc:error=str(exc)
  elapsed=time.perf_counter()-t;bad=bad+1 if error or elapsed>2 else 0;samples.append(dict(utc=time.time(),endpoint=ep,seconds=elapsed,error=error))
  with(P/'controller.jsonl').open('a')as f:f.write(json.dumps(samples[-1])+'\n')
  if bad>=3 or(error and'takes priority'in error):raise RuntimeError(error or'Controller response guard')
 if int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())>78000:raise RuntimeError('Temperature guard')
def run(cid,arm):
 global child
 check();state.update(state='testing',catalog_id=cid,arm=arm,results=results,comparisons=comparisons);save('status.json',state)
 start=time.monotonic();peak=0
 with(P/f'{arm}-{cid}.log').open('w')as log:
  child=subprocess.Popen(['/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(P/'opt_case.py'),arm,str(cid)],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  while child.poll()is None:
   good,available,rss=memory_budget(child.pid);peak=max(peak,rss)
   if not good:raise RuntimeError('Original1536MiB RSS/512MiB reserve guard')
   if time.monotonic()-start>1800:raise TimeoutError('Per-arm30minute guard')
   check();time.sleep(2)
  result=dict(catalog_id=cid,arm=arm,returncode=child.returncode,peak_rss_bytes=peak,elapsed_seconds=time.monotonic()-start);results.append(result)
  case=json.loads((P/arm/str(cid)/'result.json').read_text())
  if child.returncode and'Offline route-association budget reached'not in case.get('error',''):raise RuntimeError('Private arm failed unexpectedly; see case result')
 child=None;return case
def compare(cid,left,right):
 row=dict(catalog_id=cid,left=left,right=right)
 for name in('replayed.json','published.json','review-state.json'):
  a=(P/left/str(cid)/name).read_bytes();b=(P/right/str(cid)/name).read_bytes();row[name]=a==b
 comparisons.append(row);assert all(row[n]for n in('replayed.json','published.json','review-state.json')),'Recognition/publication comparison differs'
try:
 assert not(P/'started.json').exists()
 if MARKER.exists():
  assert MARKER.read_text()==TEXT and(P/'handoff.json').exists(),'Another analysis pause is active'
  assert subprocess.run(['systemctl','is-active','--quiet','blink-pi-opt-v3-20261206.service']).returncode!=0,'Predecessor still running'
 pins=json.loads((P/'expected-production-pins.json').read_text());assert cfg['source_sha256']==pins
 for n,d in pins.items():assert hashlib.sha256((Path('/home/dan/BlinkDRS-Controller')/n).read_bytes()).hexdigest()==d
 assert subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','CPUQuotaPerSecUSec','--value'],text=True).strip()=='1s'
 check()
 if not MARKER.exists():
  with MARKER.open('x')as f:f.write(TEXT)
 save('started.json',state);state['state']='draining_laptop';save('status.json',state);zero=None;deadline=time.time()+1800
 while time.time()<deadline:
  with sqlite3.connect('file:'+cfg['db']+'?mode=ro',uri=True,timeout=3)as c:active=c.execute("SELECT count(*)FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),)).fetchone()[0]
  zero=(zero or time.time())if active==0 else None
  if zero and time.time()-zero>=30:break
  check();time.sleep(5)
 else:raise TimeoutError('Laptop drain exceeded30minutes')
 for name in('baseline','candidate','reference','repeat'):(P/name).mkdir(exist_ok=False)
 for index,cid in enumerate((40840,40906,40907,40019,40398,40736)):
  if cid==40840:
   previous=Path('/home/dan/BlinkDVR/.deployment-checks/pi-opt-20261206')
   base=json.loads((previous/'baseline/40840/result.json').read_text());assert not base['passed']and'Offline route-association budget reached'in base['error']
   (P/'baseline/40840').mkdir();shutil.copyfile(previous/'baseline/40840/result.json',P/'baseline/40840/result.json')
   meta=next(x for x in json.loads((previous/'result.json').read_text())['results']if x['catalog_id']==40840 and x['arm']=='baseline')
   results.append(dict(meta,reused_result=str(previous/'baseline/40840/result.json')))
   cases={'baseline':base,'candidate':run(cid,'candidate')}
  else:
   arms=('baseline','candidate')if index%2==0 else('candidate','baseline');cases={arm:run(cid,arm)for arm in arms}
  if cases['baseline']['passed']and cases['candidate']['passed']:compare(cid,'baseline','candidate')
  elif cases['candidate']['passed']:
   oldref=Path('/home/dan/BlinkDVR/.deployment-checks/pi-opt-20261206-v2/reference')/str(cid)
   if cid==40840 and(oldref/'result.json').exists():
    reference=json.loads((oldref/'result.json').read_text());assert reference['passed']
    (P/'reference'/str(cid)).mkdir()
    for name in('result.json','replayed.json','published.json','review-state.json'):shutil.copyfile(oldref/name,P/'reference'/str(cid)/name)
    meta=next(x for x in json.loads((oldref.parents[1]/'result.json').read_text())['results']if x['catalog_id']==cid and x['arm']=='reference')
    results.append(dict(meta,reused_result=str(oldref/'result.json')))
   else:reference=run(cid,'reference')
   if reference['passed']:
    compare(cid,'reference','candidate')
    if cid==40840:
     repeated=run(cid,'repeat');assert repeated['passed'],'Hard-case repeat did not finish within unchanged limits'
     compare(cid,'candidate','repeat')
   else:comparisons.append(dict(catalog_id=cid,unqualified='Original algorithm with larger cache did not finish'))
  else:comparisons.append(dict(catalog_id=cid,unqualified='Candidate route-budget failure'))
 state['state']='complete'
except BaseException:state.update(state='stopped',error=traceback.format_exc())
finally:
 if child is not None and child.poll()is None:
  os.killpg(child.pid,signal.SIGTERM)
  try:child.wait(timeout=20)
  except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
 release();v=sorted(x['seconds']for x in samples);state.update(ended_utc=time.time(),results=results,comparisons=comparisons,http=dict(requests=len(v),errors=sum(x['error']is not None for x in samples),p95_ms=v[math.ceil(.95*len(v))-1]*1000 if v else None,max_ms=max(v)*1000 if v else None),claims_pause_remaining=MARKER.exists());save('status.json',state);save('result.json',state)
 print(json.dumps(state),flush=True)





