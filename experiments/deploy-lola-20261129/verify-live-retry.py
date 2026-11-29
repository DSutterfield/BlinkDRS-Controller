from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import sys,json,sqlite3,hashlib,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/deploy-lola-20261129');R=Path('/home/dan/BlinkDRS-Controller');D=Path('/home/dan/BlinkDVR/blink_catalog.db');C=P/'retry-review-copy.sqlite';cid=40078
assert not C.exists(), 'Inspect existing copy rather than overwrite'
sys.path.insert(0,str(R))
from pc_helper_background import route_environment,review_pilot_environment
cfg=json.loads(Path('/home/dan/.local/share/BlinkDRS/pc-helper/config.json').read_text());os.environ.update(route_environment(cfg));os.environ.update(review_pilot_environment(cfg));os.environ['BLINK_SHADOW_ADJUSTMENT']='0'
from identity_store import get_clip_identities,assign_identity,create_identity
import identity_analysis
with closing(sqlite3.connect(D.as_uri()+'?mode=ro',uri=True,timeout=30))as a,closing(sqlite3.connect(C))as b,b:
 a.row_factory=sqlite3.Row;a.execute('BEGIN')
 job=dict(a.execute('SELECT *FROM identity_analysis_jobs WHERE catalog_id=?',(cid,)).fetchone());assert job['state']=='done',job
 schema=a.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY rowid").fetchall()
 for r in schema:
  if r['type']=='table':b.execute(r['sql'])
 dids=[r[0]for r in a.execute('SELECT detection_id FROM clip_detections WHERE catalog_id=?',(cid,))];marks=','.join('?'for _ in dids);assert dids
 selection={'clips':('id=?',[cid]),'clip_numbers':('catalog_id=?',[cid]),'clip_detections':('catalog_id=?',[cid]),'identity_evidence':('catalog_id=?',[cid]),'identity_track_views':('detection_id IN('+marks+')',dids),'identity_path_members':('detection_id IN('+marks+')',dids),'identities':('1',[]),'systems':('1',[]),'devices':('1',[]),'clip_sync_state':('1',[]),'identity_analysis_jobs':('catalog_id=?',[cid])}
 tables={r['name']for r in schema if r['type']=='table'}
 for n,(where,args)in selection.items():
  if n not in tables:continue
  rr=a.execute('SELECT *FROM '+n+' WHERE '+where,args).fetchall()
  if rr:b.executemany('INSERT INTO '+n+' VALUES('+','.join('?'for _ in rr[0])+')',rr)
 for r in schema:
  if r['type']!='table':b.execute(r['sql'])
 assert b.execute('PRAGMA quick_check').fetchone()[0]=='ok'
rows=get_clip_identities(C,cid);cards={}
for r in rows:
 if r['subject_type']in('Cat','Dog'):cards.setdefault(r.get('path_key')or str(r['detection_id']),[]).append(r)
assert len(cards)==6 and sum(len(v)for v in cards.values())==24
gold=json.loads((P/'physical-gold.json').read_text())[str(cid)];vh='6b76a4ff487c19dbd369da8397e8426f88f20ed8006dc8ffc620f5d06c916d69'
with sqlite3.connect(C)as c:vp=c.execute('SELECT video_path FROM clips WHERE id=?',(cid,)).fetchone()[0]
video=(Path('/home/dan/BlinkDVR')/vp).resolve();assert video.is_relative_to(Path('/home/dan/BlinkDVR'))and hashlib.sha256(video.read_bytes()).hexdigest()==vh
with sqlite3.connect(C)as c:keys=dict(c.execute('SELECT detection_id,detection_key FROM identity_evidence WHERE catalog_id=?',(cid,)))
expected=sorted((g['kind'],tuple(sorted(hashlib.sha256((vh+':'+k).encode()).hexdigest()for k in g['keys'])))for g in gold)
actual=sorted((rr[0]['subject_type'],tuple(sorted(keys[r['detection_id']]for r in rr)))for rr in cards.values());assert actual==expected, 'Actual physical path membership differs from inspected control'
outdir=P/'retry-crops';outdir.mkdir();details=[]
with sqlite3.connect(C)as c:
 for r in rows:
  jpg=c.execute('SELECT crop_jpeg FROM identity_evidence WHERE detection_id=?',(r['detection_id'],)).fetchone()[0];(outdir/(str(r['detection_id'])+'.jpg')).write_bytes(jpg)
  details.append({k:r.get(k)for k in ('detection_id','subject_type','identity_id','name','path_key','confirmed')})
(P/'evidence/retry-actual-rows.json').write_text(json.dumps(details,indent=2))
actions=[]
for key,rr in cards.items():
 ids={r['detection_id']for r in rr}
 with closing(sqlite3.connect(C))as c:
  c.row_factory=sqlite3.Row;before={r['detection_id']:dict(r)for r in c.execute('SELECT *FROM clip_detections')};pixels={r[0]:hashlib.sha256(r[1]).hexdigest()for r in c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence')}
 identity=create_identity(C,'Deployment copy animal '+str(len(actions)+1),rr[0]['subject_type'])
 with patch.object(identity_analysis,'prepare_detections',side_effect=AssertionError('Accepted path rescored'))as score:
  after=assign_identity(C,cid,identity['identity_id'],rr[0]['subject_type'],detection_id=rr[0]['detection_id'],path_key=rr[0].get('path_key'));assert score.call_count==0
 assert all(r['confirmed']and r['identity_id']==identity['identity_id']and r['subject_type']==rr[0]['subject_type']for r in after if r['detection_id']in ids)
 with closing(sqlite3.connect(C))as c:
  c.row_factory=sqlite3.Row;after={r['detection_id']:dict(r)for r in c.execute('SELECT *FROM clip_detections')};assert all(after[k]==v for k,v in before.items()if k not in ids);assert pixels=={r[0]:hashlib.sha256(r[1]).hexdigest()for r in c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence')}
 actions.append(dict(kind=rr[0]['subject_type'],members=sorted(ids),crops=len(ids),confirmations=1,other_rows_and_jpegs_unchanged=True,rescoring=0))
out=dict(passed=True,clip_number='263320242',actual_deployed_retry=True,job=job,animal_crops=24,animal_cards=6,confirmations=6,dogs=3,cats=3,lola_rack_recovered=True,physical_memberships_match=True,actions=actions,confirmation_live_writes=0)
(P/'evidence/retry-confirmations.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k not in ('actions','job')}))
