from pathlib import Path
from urllib.request import urlopen
import subprocess,sqlite3,json,time,os,sys,shutil,traceback
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-validation-queue-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');OWN='Pi validation queue private profile 20261210\n';start=time.time();last=0
sys.path.insert(0,'/home/dan/BlinkDRS-Controller')
def save(name,v):
 t=P/(name+'.partial');t.write_text(json.dumps(v,indent=2));t.replace(P/name)
def heartbeat():pass # Independent controller observer owns the watchdog lease.
def probe(phase):
 global last
 heartbeat()
 if time.time()-start>2100:raise TimeoutError('Diagnostic deadline')
 if time.time()-last<3:return
 last=time.time();out={'utc':last,'phase':phase,'api':{}}
 for ep in('health','liveview/status','liveview/recording','clips?limit=20'):
  t=time.monotonic()
  with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as r:v=json.load(r)
  elapsed=time.monotonic()-t;out['api'][ep]=elapsed
  if elapsed>1.5 or(ep=='health'and v['status']!='ok'):raise RuntimeError('Controller response guard')
  if(ep=='liveview/status'and v.get('active'))or(ep=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Live View/recording priority')
 with(P/'samples.jsonl').open('a')as f:f.write(json.dumps(out)+'\n')
def ro():
 c=sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2);c.row_factory=sqlite3.Row;return c
child=None;owned=False
try:
 probe('preflight');fd=os.open(M,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w')as f:f.write(OWN)
 owned=True;stable=None
 while True:
  probe('draining')
  with ro()as c:active=[r[0]for r in c.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
  save('state.json',{'phase':'draining','active':active,'utc':time.time()})
  if not active:
   if stable is None:stable=time.time()
   if time.time()-stable>=20:break
  else:stable=None
  time.sleep(4)
 from pc_helper_inputs import publication_context,clip_context,reference_context,validate_reference_guard
 target=P/'scoring.sqlite'
 if not target.exists():
  with ro()as source,sqlite3.connect(target)as dest:
   source.execute('BEGIN');source.execute('SELECT schema_version FROM schema_info').fetchone();source.backup(dest,pages=128,progress=lambda *args:probe('snapshot'),sleep=.01)
 with sqlite3.connect(target)as c:
  c.row_factory=sqlite3.Row;before=publication_context(c);c.execute('PRAGMA foreign_keys=ON')
  for cid in(43027,43028):
   m=json.loads((P/str(cid)/'manifest.json').read_text());assert clip_context(c,cid)==m['clip_context_sha256']and reference_context(c,cid)==m['reference_context_sha256']and validate_reference_guard(c,cid,m['reference_guard'])
   assert c.execute('SELECT count(*)FROM clip_detections WHERE catalog_id=? AND confirmed=1',(cid,)).fetchone()[0]==0
   assert c.execute('SELECT count(*)FROM identity_samples s JOIN clip_detections d USING(detection_id)WHERE d.catalog_id=?',(cid,)).fetchone()[0]==0
   c.execute('DELETE FROM clip_detections WHERE catalog_id=? AND confirmed=0',(cid,))
  c.commit();assert publication_context(c)==before
 from pc_helper_snapshot import export_references
 import hashlib
 for cid in(43027,43028):
  probe('fixture');F=P/str(cid);m=json.loads((F/'manifest.json').read_text())
  if not(F/'references.sqlite').exists():export_references(str(target),F/'references.sqlite',cid,m['context_sha256'],expected_clip_context=m['clip_context_sha256'])
  with sqlite3.connect((F/'references.sqlite').as_uri()+'?mode=ro',uri=True)as refs:
   refs.row_factory=sqlite3.Row;assert validate_reference_guard(refs,cid,m['reference_guard'])and reference_context(refs,cid)==m['reference_context_sha256']
  with ro()as c:video=c.execute('SELECT video_path FROM clips WHERE id=?',(cid,)).fetchone()[0]
  source=(Path('/home/dan/BlinkDVR')/video).resolve();assert source.is_relative_to('/home/dan/BlinkDVR');shutil.copyfile(source,F/'video.mp4');assert hashlib.sha256((F/'video.mp4').read_bytes()).hexdigest()==m['video_sha256']
  save('state.json',{'phase':'profiling','catalog_id':cid,'utc':time.time()});child=subprocess.Popen(['/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(P/'validation_case.py'),str(cid)])
  while child.poll()is None:probe('profiling_'+str(cid));time.sleep(4)
  assert child.returncode==0,'Private profile failed';child=None
 save('result.json',{'passed':True,'completed_utc':time.time(),'live_results_untouched':True})
except BaseException as e:
 save('result.json',{'passed':False,'error':repr(e),'traceback':traceback.format_exc(),'utc':time.time()})
finally:
 if child is not None and child.poll()is None:child.terminate();child.wait(timeout=15)
 if owned and M.exists()and M.read_text()==OWN:M.unlink()
 save('state.json',{'phase':'finished','utc':time.time(),'own_pause_released':not(M.exists()and M.read_text()==OWN)})
