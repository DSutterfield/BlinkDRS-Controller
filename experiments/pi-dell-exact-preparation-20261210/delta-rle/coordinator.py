from pathlib import Path
import subprocess,sqlite3,os,json,time,traceback
from pause_ownership import acquire,release,old_active
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-exact-fastcache-20261210');F=Path('/home/dan/BlinkDVR/.deployment-checks/pi-validation-queue-20261210');OLD=Path('/home/dan/BlinkDVR/.deployment-checks/pi-exact-preparation-20261210');start=time.time();child=None;owned=False
def save(n,v):
 t=P/(n+'.partial');t.write_text(json.dumps(v,indent=2));t.replace(P/n)
def state(phase,**v):save('state.json',{'phase':phase,'utc':time.time(),**v})
def deadline():
 if time.time()-start>1800:raise TimeoutError('Fast-cache diagnostic deadline')
def active():
 with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2)as c:return [r[0]for r in c.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
def execute(args,label):
 global child
 state(label);child=subprocess.Popen(args,env=dict(os.environ,BLINK_PRIVATE_FIXTURE_ROOT=str(F)))
 while child.poll()is None:deadline();time.sleep(3)
 code=child.returncode;child=None;assert code==0,label+' failed'
try:
 ready_until=time.time()+900
 while not(P/'ready.json').exists():
  if time.time()>ready_until:raise TimeoutError('No qualified fast-cache package; resume production')
  deadline();state('waiting_for_qualified_package');time.sleep(3)
 import hashlib
 pins=json.loads((P/'ready.json').read_text())['files'];assert all(hashlib.sha256((P/n).read_bytes()).hexdigest()==h for n,h in pins.items())
 py='/home/dan/BlinkDRS-Controller/.venv-ai/bin/python'
 execute([py,'-B',str(P/'run_tests.py')],'native_fastcache_safety_tests')
 execute([py,'-B',str(P/'comparison_case.py'),'candidate','--selftest'],'native_fastcache_import')
 while not(P/'dell-phase-complete.json').exists():deadline();state('waiting_for_dell_loaded_comparison');time.sleep(3)
 assert json.loads((P/'dell-phase-complete.json').read_text())['passed']
 until=time.time()+20
 while True:
  try:
   if json.loads((P/'heartbeat.json').read_text())['expires']>time.time()+30:break
  except(OSError,ValueError):pass
  if time.time()>until:raise TimeoutError('Independent watchdog is not ready')
  time.sleep(.2)
 how=acquire();owned=True;state('draining',acquisition=how)
 assert json.loads((OLD/'result.json').read_text())['passed'],'Previous private output qualification failed'
 stable=None
 while True:
  deadline();jobs=active();state('draining',active_catalog_ids=jobs)
  if not jobs:
   if stable is None:stable=time.time()
   if time.time()-stable>=20:break
  else:stable=None
  time.sleep(3)
 comparisons=[]
 for mode,cid in(('candidate',43027),('candidate',43028),('frame-only',43027),('frame-only',43028)):
  run='pi-fastcache-'+mode+'-'+str(cid);execute([py,'-B',str(P/'comparison_case.py'),mode,str(cid),run],'comparing_'+run);got=json.loads((P/'runs'/run/'result.json').read_text());baseline=json.loads((OLD/'runs'/('pi-baseline-'+str(cid))/'result.json').read_text());fields=('recovered_sha256','prepared_sha256','publication_sha256','publication_context_sha256');assert all(got[k]==baseline[k]for k in fields),'Fast-cache output mismatch'
  before=baseline['replay_seconds']+baseline['prepare_seconds'];after=got['replay_seconds']+got['prepare_seconds'];comparisons.append({'variant':mode,'catalog_id':cid,'all_outputs_exact':True,'baseline_seconds':before,'candidate_seconds':after,'improvement_percent':100*(before-after)/before})
 save('result.json',{'passed':True,'comparisons':comparisons,'utc':time.time(),'production_unchanged':True})
except BaseException as e:save('result.json',{'passed':False,'error':repr(e),'traceback':traceback.format_exc(),'utc':time.time()})
finally:
 if child and child.poll()is None:child.terminate();child.wait(timeout=15)
 if owned:release()
 state('finished')
