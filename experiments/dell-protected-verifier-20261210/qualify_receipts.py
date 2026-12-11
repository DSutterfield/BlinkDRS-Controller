"""Protected-role receipt qualification1.0.0,2026-12-10. Private rollback only."""
from pathlib import Path
from contextlib import closing
import sys,os,json,sqlite3,re,time,pwd
P=Path(__file__).resolve().parent;sys.path[:0]=[str(P),'/home/dan/BlinkDRS-Controller']
OLD=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');F=OLD/'fixture';ROOT=Path('/var/lib/blinkdrs-verifier')
os.environ.update(json.loads((P/'route-flags.json').read_text()));os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
import cv2
cv2.setNumThreads(1)
from verifier_receipt import read_receipt,validate_current
from verifier_wire import canonical,sha,atomic
from pc_helper_wire import encode_rows
from handoff_boundary import restore
from identity_analysis import prepare_detections,publish_prepared
from pc_helper_inputs import publication_context
uid=pwd.getpwnam('blink-verifier').pw_uid;gallery=json.loads((P/'gallery-manifest-private.json').read_text())
expected=json.loads((P/'issued-jobs-private.json').read_text());results=[];started=time.time()
def published(c,cid,dids):
 out={}
 for table, in c.execute("SELECT name FROM sqlite_master WHERE type='table'AND name NOT LIKE 'sqlite_%'ORDER BY name"):
  assert re.fullmatch('[A-Za-z_][A-Za-z0-9_]*',table);cols=[r[1]for r in c.execute('PRAGMA table_info('+table+')')]
  if 'detection_id'in cols:where='detection_id IN('+','.join('?'for _ in dids)+')';args=dids
  elif 'catalog_id'in cols:where='catalog_id=?';args=(cid,)
  else:continue
  def value(v):return dict(bytes_sha256=sha(v),bytes=len(v))if isinstance(v,bytes)else v
  out[table]=sorted([{k:value(r[k])for k in r.keys()if k not in('created_at','updated_at')}for r in c.execute('SELECT *FROM '+table+' WHERE '+where,args)],key=canonical)
 return sha(canonical(out))
for row in expected:
 cid=row['catalog_id'];jid=row['job_id'];end=time.time()+1800
 while not(ROOT/'results'/(jid+'.json')).exists():
  if time.time()>end:raise TimeoutError('Protected result not ready; all original work retained')
  time.sleep(5)
 job,result=read_receipt(ROOT,jid,uid);assert job['kind']=='qualification'and job['binding']['catalog_id']==cid
 golden=json.loads((OLD/'runs'/('pi-shadow-'+str(cid))/'result.json').read_text());m=json.loads((F/str(cid)/'manifest.json').read_text());packet=json.loads((F/str(cid)/'pending-result.json').read_text())
 assert sha(canonical(result['rows']))==golden['recovered_sha256'],'Protected native output differs'
 assert sha((F/str(cid)/'pending-result.json').read_bytes())==job['binding']['packet_sha256'],'Original packet bytes differ'
 assert sha((F/str(cid)/'manifest.json').read_bytes())==job['files']['manifest']['sha256']==job['binding']['manifest_sha256'],'Original manifest file bytes differ'
 assert sha(canonical(m))==packet['manifest_sha256'],'Canonical manifest-to-packet binding differs'
 with closing(sqlite3.connect((F/'scoring.sqlite').as_uri()+'?mode=ro',uri=True,timeout=2))as c:
  c.row_factory=sqlite3.Row;before=publication_context(c);assert before==golden['publication_context_sha256'];assert c.execute('SELECT COUNT(*)FROM clip_detections WHERE catalog_id=?',(cid,)).fetchone()[0]==0
  validate_current(c,job,m,gallery['binding']);obs=restore(dict(rows=result['rows'],capabilities=result['capabilities']),packet,c,m['video_sha256']);prepared=prepare_detections(c,cid,obs,fingerprint=m['video_sha256'])
  values=[dict(item=encode_rows([t],True)[0],identity_id=iid,similarity=score,ranks=ranks,cat_review=t.get('_cat_review'),dog_review=t.get('_dog_review'))for t,iid,score,ranks in prepared]
  assert sha(canonical(values))==golden['prepared_sha256'],'Protected bounded-gallery replay changed original Pi scoring'
 with closing(sqlite3.connect(F/'scoring.sqlite',timeout=2))as c:
  c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.execute('SAVEPOINT private_protected_role')
  try:
   publish_prepared(c,cid,m['video_sha256'],obs,prepared);dids=[r[0]for r in c.execute('SELECT detection_id FROM clip_detections WHERE catalog_id=?',(cid,))];assert published(c,cid,dids)==golden['publication_sha256'],'Protected bounded-gallery replay changed original Pi publication'
  finally:c.execute('ROLLBACK TO private_protected_role');c.execute('RELEASE private_protected_role')
  assert publication_context(c)==before and c.execute('SELECT COUNT(*)FROM clip_detections WHERE catalog_id=?',(cid,)).fetchone()[0]==0
 results.append(dict(catalog_id=cid,protected_owner_uid=uid,source_exact=True,prepared_exact_original_pi=True,publication_exact_original_pi=True,groups=len(result['capabilities']['groups']),native_identity_decisions=len(result['capabilities']['decisions']),private_publication_rolled_back=True))
 atomic(P/'qualification-progress.json',dict(cases=results,utc=time.time()));print(json.dumps(results[-1]),flush=True)
atomic(P/'protected-qualification-results.json',dict(passed=True,cases=results,seconds=time.time()-started,live_publication=False,pi_final_acceptance_unchanged=True))
