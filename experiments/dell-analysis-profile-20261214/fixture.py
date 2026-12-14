"""Read-only accepted-evidence fixture1.0.0,2026-12-14; no live claims/writes."""
from pathlib import Path
from contextlib import closing
import sqlite3,json,hashlib,gzip,shutil,zipfile,time,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-analysis-profile-20261214');A=Path('/home/dan/BlinkDVR/.verifier-completed-store-v1');P.mkdir(exist_ok=True);os.chown(P,1000,1000);C=P/'corpus';C.mkdir(mode=0o700)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
rows=[]
with closing(sqlite3.connect('file:'+str(A/'index.sqlite')+'?mode=ro',uri=True))as ledger,closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True))as catalog:
 for cid in(44055,44053,44058):
  found=[(jid,json.loads(raw))for jid,raw in ledger.execute('select jid,job from jobs where archived=1')if json.loads(raw)['binding']['catalog_id']==cid];assert len(found)==1;jid,j=found[0];record=json.loads((A/'jobs'/(jid+'.json')).read_text());assert record['catalog_id']==cid and record['packet_sha']==j['binding']['packet_sha256'];case=C/str(cid);case.mkdir()
  for key,name in(('input:video','video.mp4'),('input:references','references.sqlite'),('manifest.json','manifest.json')):
   h=record['objects'][key];meta=ledger.execute('select path,bytes,raw_bytes,stored_sha from objects where sha=?',(h,)).fetchone();src=(A/meta[0]).resolve();assert src.is_relative_to(A)and src.stat().st_size==meta[1]and sha(src)==meta[3]
   with gzip.open(src,'rb')as source,(case/name).open('wb')as dest:shutil.copyfileobj(source,dest,1048576)
   assert(case/name).stat().st_size==meta[2]and sha(case/name)==h
  m=json.loads((case/'manifest.json').read_text());r=catalog.execute('select status,result_sha256,manifest from pc_helper_leases where token=?',(m['token'],)).fetchone();assert r and r[0]=='accepted'and r[1]==record['packet_sha']and json.loads(r[2])==m
  assert sha(case/'video.mp4')==m['video_sha256']and sha(case/'references.sqlite')==m['references_sha256'];camera,duration=catalog.execute('select device_name_snapshot,duration_ms from clips where id=?',(cid,)).fetchone();rows.append(dict(catalog_id=cid,camera=camera,duration_ms=duration,accepted_packet_sha256=record['packet_sha'],references_bytes=(case/'references.sqlite').stat().st_size,video_bytes=(case/'video.mp4').stat().st_size))
files={str(f.relative_to(C)):sha(f)for f in C.rglob('*')if f.is_file()};(C/'corpus.json').write_text(json.dumps(dict(version='1.0.0',utc=time.time(),clips=rows,files=files),indent=2))
with zipfile.ZipFile(P/'private-corpus.zip','w',zipfile.ZIP_DEFLATED,compresslevel=1)as z:
 for f in C.rglob('*'):
  if f.is_file():z.write(f,str(f.relative_to(C)))
result=dict(passed=True,clips=rows,manifest_sha256=sha(C/'corpus.json'),zip_sha256=sha(P/'private-corpus.zip'),live_claims=0,live_catalog_writes=0,original_archives_unchanged=True);(P/'fixture-result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
for f in P.rglob('*'):
 if f.is_file():os.chown(f,1000,1000);f.chmod(0o600)
os.chown(C,1000,1000)
