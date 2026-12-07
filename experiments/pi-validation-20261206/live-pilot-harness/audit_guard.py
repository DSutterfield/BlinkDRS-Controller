"""Guarded opposite-arm recognition audit of live samples1.0.0,2026-12-06."""
from pathlib import Path
import sys,json,time,subprocess,os,signal,traceback,sqlite3,math
from urllib.request import urlopen
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-live-opt-20261206');MARK=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');TEXT='BlinkDRS live optimization recognition audit20261206\n'
def release():
 if MARK.exists()and MARK.read_text()==TEXT:MARK.unlink()
if sys.argv[1:]==['--cleanup']:release();raise SystemExit(0)
sys.path.insert(0,'/home/dan/BlinkDRS-Controller');from pi_standby_supervisor import memory_budget
results=[];child=None;error=None;http=[];bad=0;start=time.time()
def check():
 global bad
 for ep in('health','clips?limit=10','liveview/status','liveview/recording'):
  t=time.perf_counter();err=None;v={}
  try:
   with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as response:v=json.load(response)
  except Exception as exc:err=str(exc)
  elapsed=time.perf_counter()-t;bad=bad+1 if err or elapsed>2 else 0;http.append(dict(utc=time.time(),endpoint=ep,seconds=elapsed,error=err))
  if bad>=3:raise RuntimeError('Controller responsiveness guard')
  if ep=='liveview/status'and v.get('active'):raise RuntimeError('Live View takes priority')
  if ep=='liveview/recording'and v.get('state')not in(None,'idle','saved'):raise RuntimeError('Recording takes priority')
 if int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())>78000:raise RuntimeError('Temperature guard')
try:
 assert json.loads((P/'control.json').read_text())['state']=='recovered','Pilot must recover before private quality checks'
 from pilot_control import verify
 verify();assert not MARK.exists(),'Another pause is active'
 with MARK.open('x')as f:f.write(TEXT)
 deadline=time.time()+1800;zero=None
 while time.time()<deadline:
  with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:n=db.execute("SELECT count(*)FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),)).fetchone()[0]
  zero=(zero or time.time())if n==0 else None
  if zero and time.time()-zero>=25:break
  check();time.sleep(5)
 else:raise TimeoutError('Safe quality-check drain exceeded30minutes')
 for sample in sorted((P/'samples').glob('*/sample.json')):
  meta=json.loads(sample.read_text())
  if not(sample.parent/'receipt.json').exists()or not(sample.parent/'capture-timing.json').exists()or(sample.parent/'capture-failure.json').exists():continue
  attempts=['candidate'if meta['arm']=='baseline'else'baseline']
  while attempts:
   choice=attempts.pop(0);folder=sample.parent/('audit-'+choice);peak=0;begun=time.time()
   if(folder/'result.json').exists():r=json.loads((folder/'result.json').read_text())
   else:
    with(sample.parent/('audit-'+choice+'.log')).open('w')as log:
     child=subprocess.Popen(['/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(P/'audit_case.py'),meta['token'],choice],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
     while child.poll()is None:
      good,available,rss=memory_budget(child.pid);peak=max(peak,rss)
      if not good:raise RuntimeError('Private audit memory guard')
      if time.time()-begun>1200:raise TimeoutError('Private audit20minute guard')
      check();time.sleep(2)
    r=json.loads((folder/'result.json').read_text());r.update(peak_rss_bytes=peak,phase=meta['phase'],catalog_id=meta['catalog_id']);child=None
   results.append(r)
   (P/'audit-run-status.json').write_text(json.dumps(dict(state='testing',results=results,current_catalog_id=meta['catalog_id'],arm=choice)))
   if not r['passed']:
    if choice=='baseline'and'Offline route-association budget reached'in r.get('error',''):attempts.append('reference')
    else:raise AssertionError('Live recognition consistency audit failed: '+json.dumps(r))
except BaseException:error=traceback.format_exc()
finally:
 if child and child.poll()is None:
  os.killpg(child.pid,signal.SIGTERM)
  try:child.wait(timeout=10)
  except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
 release();v=sorted(r['seconds']for r in http);out=dict(state='complete'if error is None and results else'stopped',results=results,error=error,started_utc=start,ended_utc=time.time(),claims_pause_remaining=MARK.exists(),http=dict(requests=len(http),errors=sum(r['error']is not None for r in http),p95_ms=v[math.ceil(.95*len(v))-1]*1000 if v else None,max_ms=max(v)*1000 if v else None));(P/'audit-run-result.json').write_text(json.dumps(out,indent=2));print(json.dumps(out),flush=True)
if out['state']!='complete':raise SystemExit(1)
