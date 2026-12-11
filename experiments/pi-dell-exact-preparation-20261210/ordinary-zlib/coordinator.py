from pathlib import Path
from urllib.request import urlopen
import os,sys,time,subprocess,sqlite3,json,hashlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-exact-preparation-20261210');R=Path('/home/dan/BlinkDRS-Controller');F=Path('/home/dan/BlinkDVR/.deployment-checks/pi-validation-queue-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');OWN='Pi exact preparation private comparison 20261210\n';started=time.time();owned=False;child=None
def save(n,v):
 tmp=P/(n+'.partial');tmp.write_text(json.dumps(v,indent=2));tmp.replace(P/n)
def state(phase,**data):save('state.json',{'phase':phase,'utc':time.time(),**data})
def active():
 with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2)as c:return [r[0]for r in c.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
def deadline():
 if time.time()-started>2400:raise TimeoutError('Private comparison deadline')
def execute(argv,label):
 global child
 deadline();state(label);child=subprocess.Popen(argv,env=dict(os.environ,BLINK_PRIVATE_FIXTURE_ROOT=str(F)))
 while child.poll()is None:deadline();time.sleep(3)
 code=child.returncode;child=None;assert code==0,label+' failed'
try:
 pins=json.loads((P/'bundle-hashes.json').read_text());assert all(hashlib.sha256((P/n).read_bytes()).hexdigest()==h for n,h in pins.items())
 sources=json.loads((P/'pi-source-hashes.json').read_text());assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in sources.items())
 py=str(R/'.venv-ai/bin/python');execute([py,'-B',str(P/'run_tests.py')],'native_safety_tests')
 for mode in('baseline','candidate'):execute([py,'-B',str(P/'comparison_case.py'),mode,'--selftest'],'native_import_'+mode)
 assert json.loads((P/'heartbeat.json').read_text())['expires']>time.time()+30
 fd=os.open(M,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w')as f:f.write(OWN)
 owned=True;stable=None
 while True:
  deadline();jobs=active();state('draining',active_catalog_ids=jobs)
  if not jobs:
   if stable is None:stable=time.time()
   if time.time()-stable>=20:break
  else:stable=None
  time.sleep(4)
 while not(P/'fixture-transfer-complete.json').exists():deadline();state('waiting_for_frozen_fixture_transfer');time.sleep(3)
 results={}
 for mode,cid in(('baseline',43027),('candidate',43028),('candidate',43027),('baseline',43028)):
  runid='pi-'+mode+'-'+str(cid);execute([py,'-B',str(P/'comparison_case.py'),mode,str(cid),runid],'comparing_'+runid);result=json.loads((P/'runs'/runid/'result.json').read_text());assert result['passed'];results[(mode,cid)]=result
 comparisons=[]
 for cid in(43027,43028):
  b=results[('baseline',cid)];c=results[('candidate',cid)];fields=('recovered_sha256','prepared_sha256','publication_sha256','publication_context_sha256');exact=all(b[k]==c[k]for k in fields);assert exact,'Candidate recognition/publication mismatch'
  before=b['replay_seconds']+b['prepare_seconds'];after=c['replay_seconds']+c['prepare_seconds'];comparisons.append({'catalog_id':cid,'all_outputs_exact':exact,'baseline_seconds':before,'candidate_seconds':after,'improvement_percent':100*(before-after)/before})
 save('result.json',{'passed':True,'comparisons':comparisons,'finished_utc':time.time(),'production_unchanged':True})
except BaseException as e:
 import traceback
 save('result.json',{'passed':False,'error':repr(e),'traceback':traceback.format_exc(),'utc':time.time()})
finally:
 if child is not None and child.poll()is None:child.terminate();child.wait(timeout=15)
 if owned and M.exists()and M.read_text()==OWN:M.unlink()
 state('finished',own_pause_released=not(M.exists()and M.read_text()==OWN))
