"""Shadow reference1.1.0,2026-12-10: one private Pi validator, production work retained."""
from pathlib import Path
from contextlib import closing
import time,json,sqlite3,subprocess,os,hashlib,traceback
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');OWN='Pi broader shadow reference20261210\n';started=time.time();child=None;owned=False
def save(n,v):
 t=P/(n+'.partial');t.write_text(json.dumps(v,indent=2));t.replace(P/n)
def state(phase,**more):save('state.json',dict(phase=phase,utc=time.time(),**more))
def deadline():
 if time.time()-started>2400:raise TimeoutError('Pi private reference deadline')
def active():
 with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2))as c:return[r[0]for r in c.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
try:
 assert json.loads((P/'fixtures-ready.json').read_text())['passed'];cases=json.loads((P/'cases.json').read_text());assert len(cases)==12
 pins=json.loads((P/'harness-hashes.json').read_text());assert all(hashlib.sha256((P/n).read_bytes()).hexdigest()==h for n,h in pins.items())
 runtime=json.loads((P/'expected-pi-runtime.json').read_text());assert all(hashlib.sha256((Path('/home/dan/BlinkDRS-Controller')/n).read_bytes()).hexdigest()==v['sha256']for n,v in runtime['files'].items())
 py='/home/dan/BlinkDRS-Controller/.venv-ai/bin/python';subprocess.run([py,'-B',str(P/'comparison_case.py'),'baseline','--selftest'],check=True)
 until=time.time()+20
 while True:
  try:
   if json.loads((P/'heartbeat.json').read_text())['expires']>time.time()+30:break
  except(OSError,ValueError):pass
  if time.time()>until:raise TimeoutError('Independent watchdog not ready')
  time.sleep(.2)
 fd=os.open(M,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w')as f:f.write(OWN)
 owned=True;stable=None;drain_until=time.time()+900
 while True:
  deadline();jobs=active();state('draining',active_catalog_ids=jobs)
  if not jobs:
   if stable is None:stable=time.time()
   if time.time()-stable>10:break
  else:stable=None
  if time.time()>drain_until:raise TimeoutError('Live drain deadline; current clips never cancelled')
  time.sleep(3)
 results=[]
 for row in cases:
  deadline();cid=row['catalog_id'];run='pi-shadow-'+str(cid);state('validating',catalog_id=cid,completed=len(results));trial=time.time();child=subprocess.Popen([py,'-B',str(P/'comparison_case.py'),'baseline',str(cid),run],env=dict(os.environ,BLINK_PRIVATE_FIXTURE_ROOT=str(P/'fixture')))
  while child.poll()is None:
   deadline()
   if time.time()-trial>900:raise TimeoutError('Private case deadline')
   time.sleep(3)
  code=child.returncode;child=None;assert code==0,'Private native reference failed for'+str(cid)
  result=json.loads((P/'runs'/run/'result.json').read_text());assert result['passed'];results.append(dict(catalog_id=cid,run=run));save('pi-progress.json',dict(completed=results,utc=time.time()))
 save('pi-result.json',dict(passed=True,cases=results,utc=time.time(),production_results_untouched=True))
except BaseException as e:save('pi-result.json',dict(passed=False,error=repr(e),traceback=traceback.format_exc(),utc=time.time()))
finally:
 if child and child.poll()is None:child.terminate();child.wait(timeout=15)
 if owned and M.exists()and M.read_text()==OWN:M.unlink()
 state('finished',own_pause_released=not(M.exists()and M.read_text()==OWN))
