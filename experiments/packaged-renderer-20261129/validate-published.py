from pathlib import Path
import json,sys,sqlite3,shutil,hashlib,os
from contextlib import closing
from unittest.mock import patch
P=Path('/home/dan/BlinkDVR/.deployment-checks/packaged-renderer-20261129');F=P.parent/'renderer-full-20261129';sys.path.insert(0,str(P/'source'))
os.environ.update(BLINK_ANIMAL_REVIEW_ROUTES='1',BLINK_CAT_PRESENCE_PATHS='1',BLINK_POSSIBLE_ID_ZOOM='0',BLINK_SHADOW_ADJUSTMENT='0',BLINK_MOTION_PRESENCE_DISCOVERY='0',BLINK_DOG_REVIEW_PILOT='1',BLINK_NAME_FIRST_PILOT='1',BLINK_SAVED_VIEW_REVIEW_PILOT='1')
from identity_store import get_clip_identities,assign_identity
import identity_analysis
sha=lambda x:hashlib.sha256(x).hexdigest()
truth=json.loads((F/'main-truth.json').read_text());gold=json.loads((F/'primary-gold.json').read_text())
def overlap(a,b):
 inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));return inter/max(1,(a[2]-a[0])*(a[3]-a[1]),(b[2]-b[0])*(b[3]-b[1]))
results=[];canonical={}
for role in ('baseline','candidate'):
 for cid in (40019,39291,39336):
  D=P/'load'/role/str(cid)/'catalog.sqlite'
  with sqlite3.connect(D)as c:
   assert c.execute('SELECT state FROM identity_analysis_jobs WHERE catalog_id=?',(cid,)).fetchone()[0]=='done'
   assert c.execute("SELECT COUNT(*) FROM pc_helper_leases WHERE status='accepted'").fetchone()[0]==1
   manifest=json.loads(c.execute('SELECT manifest FROM pc_helper_leases').fetchone()[0]);keys=dict(c.execute('SELECT detection_id,detection_key FROM identity_evidence WHERE catalog_id=?',(cid,)));images=dict(c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence WHERE catalog_id=?',(cid,)))
  sourcefile=next((F/'validation').glob('*-'+str(cid)+'-packet/sources.json'));sources={sha((manifest['video_sha256']+':'+t['key']).encode()):t for t in json.loads(sourcefile.read_text())};rows=get_clip_identities(D,cid);groups={}
  for r in rows:
   t=sources[keys[r['detection_id']]]
   if cid==40019:actor=truth['source_keys'].get(t['key'])
   else:
    hits={g['actor']for g in gold[str(cid)]if overlap(t['review_crop_box'],g['box'])>=.5};assert len(hits)==1;actor=next(iter(hits))
   assert actor is not None;kind='Person'if actor=='person'else'Dog'if'dog'in actor else'Cat';assert r['subject_type']==kind and not r['confirmed'];groups.setdefault(actor,[]).append(r)
  expected={'light_dog','dark_dog','black_white_cat','person'}if cid==40019 else{'Bella'}if cid==39291 else{'Jiminy','Kushka','Lola'};assert set(groups)==expected
  animal={a:rr for a,rr in groups.items()if a!='person'}
  for actor,rr in animal.items():
   paths={r.get('path_key')or str(r['detection_id'])for r in rr};assert len(paths)==1,(role,cid,actor,'split');assert {r['detection_id']for r in rows if(r.get('path_key')or str(r['detection_id']))in paths}=={r['detection_id']for r in rr},(role,cid,actor,'mixed')
  normalized=sorted((keys[r['detection_id']],r['subject_type'],sha(images[r['detection_id']]),tuple(sorted(keys[q['detection_id']]for q in rows if(q.get('path_key')or str(q['detection_id']))==(r.get('path_key')or str(r['detection_id'])))))for r in rows)
  if role=='baseline':canonical[cid]=normalized
  else:
   assert canonical[cid]==normalized,('Published output changed',cid)
   T=P/'confirmation-load'/str(cid);T.mkdir(parents=True,exist_ok=True);target=T/'catalog.sqlite';assert not target.exists();shutil.copy2(D,target)
   for actor,rr in animal.items():
    with closing(sqlite3.connect(target))as c:
     c.row_factory=sqlite3.Row;before={r['detection_id']:dict(r)for r in c.execute('SELECT * FROM clip_detections')};pixels={r[0]:sha(r[1])for r in c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence')}
    members={r['detection_id']for r in rr};kind=rr[0]['subject_type']
    with patch.object(identity_analysis,'prepare_detections',side_effect=AssertionError('Accepted path rescored'))as score:
     afterrows=assign_identity(target,cid,None,kind,detection_id=rr[0]['detection_id'],path_key=rr[0].get('path_key'));assert score.call_count==0
    assert all(r['confirmed']and r['subject_type']==kind for r in afterrows if r['detection_id']in members)
    with closing(sqlite3.connect(target))as c:
     c.row_factory=sqlite3.Row;after={r['detection_id']:dict(r)for r in c.execute('SELECT * FROM clip_detections')};assert all(after[k]==v for k,v in before.items()if k not in members);assert pixels=={r[0]:sha(r[1])for r in c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence')}
  results.append(dict(role=role,catalog_id=cid,passed=True,animals=len(animal),animal_crops=sum(len(rr)for rr in animal.values()),confirmations=len(animal),other_animals_unchanged=True,rescoring=0))
(P/'evidence/published-load-validation.json').write_text(json.dumps(dict(passed=True,identical_published_membership_types_pixels=True,results=results),indent=2));print(json.dumps(results))

