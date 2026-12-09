from pathlib import Path
from urllib.request import urlopen
import sqlite3,time,json,sys,hashlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');R=Path('/home/dan/BlinkDRS-Controller');sys.path.insert(0,str(R));from pc_helper_inputs import publication_context,clip_context,validate_reference_guard,reference_context
m=json.loads((P/'manifest.json').read_text());target=P/'scoring.sqlite';assert not target.exists();started=time.monotonic();last=0;samples=[]
def progress(status,remaining,total):
 global last
 now=time.monotonic()
 if now-started>300:raise TimeoutError('Private snapshot deadline')
 if now-last<2:return
 last=now;record={'utc':time.time(),'remaining_pages':remaining,'total_pages':total,'api':{}}
 for e in ['health','liveview/status','liveview/recording']:
  t=time.monotonic()
  with urlopen('http://127.0.0.1:8000/api/v1/'+e,timeout=2)as r:v=json.load(r)
  seconds=time.monotonic()-t;record['api'][e]=seconds
  if seconds>1.5:raise RuntimeError('Controller latency guard')
  if e=='health'and v['status']!='ok':raise RuntimeError('Controller health guard')
  if(e=='liveview/status'and v.get('active'))or(e=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Live View/recording priority')
 samples.append(record);(P/'snapshot-progress.json').write_text(json.dumps(record));
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2)as source,sqlite3.connect(target)as dest:
 source.execute('BEGIN');source.execute('SELECT schema_version FROM schema_info').fetchone();source.backup(dest,pages=256,progress=progress,sleep=.01)
with sqlite3.connect(target)as c:
 c.row_factory=sqlite3.Row;before=publication_context(c);own=clip_context(c,42669);assert own==m['clip_context_sha256'];assert validate_reference_guard(c,42669,m['reference_guard']);assert reference_context(c,42669)==m['reference_context_sha256'];assert c.execute('SELECT count(*)FROM clip_detections WHERE catalog_id=42669 AND confirmed=1').fetchone()[0]==0
 assert c.execute('SELECT count(*)FROM identity_samples s JOIN clip_detections d USING(detection_id)WHERE d.catalog_id=42669').fetchone()[0]==0
 c.execute('PRAGMA foreign_keys=ON');removed=c.execute('DELETE FROM clip_detections WHERE catalog_id=42669 AND confirmed=0').rowcount;c.commit();assert publication_context(c)==before and clip_context(c,42669)==own and validate_reference_guard(c,42669,m['reference_guard'])
digest=hashlib.sha256()
with target.open('rb')as stream:
 for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
out=dict(utc=time.time(),seconds=time.monotonic()-started,private_prepublication_rows_removed=removed,live_database_read_only=True,completed_live_result_untouched=True,reference_guard_exact=True,clip_context_exact=True,publication_context=before,bytes=target.stat().st_size,sha256=digest.hexdigest(),samples=samples);(P/'snapshot-result.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k!='samples'}))
