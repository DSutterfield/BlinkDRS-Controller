from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import sys,json,sqlite3,shutil,hashlib
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'source'));from identity_store import get_clip_identities,assign_identity
import identity_analysis
T=P/'validation/fresh-slot3-0-39336-packet';D=P/'named-confirmation.sqlite';shutil.copy2(T/'catalog.sqlite',D);meta=json.loads((T/'sources.json').read_text());native={t['key']:t for t in meta};gold=json.loads((P/'primary-gold.json').read_text())['39336'];sha=lambda b:hashlib.sha256(b).hexdigest()
with sqlite3.connect(D)as c:
 c.execute('UPDATE clip_detections SET confirmed=0,identity_id=NULL WHERE catalog_id=39336');c.execute('DELETE FROM clip_reviews WHERE catalog_id=39336');keys=dict(c.execute('SELECT detection_id,detection_key FROM identity_evidence WHERE catalog_id=39336'));video=sha((P/'archive/39336.mp4').read_bytes());sources={sha((video+':'+t['key']).encode()):t for t in meta}
def overlap(a,b):
 inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));return inter/max(1,(a[2]-a[0])*(a[3]-a[1]),(b[2]-b[0])*(b[3]-b[1]))
rows=get_clip_identities(D,39336);actors={a:[]for a in ('Jiminy','Kushka','Lola')}
for r in rows:
 t=sources[keys[r['detection_id']]];names={g['actor']for g in gold if overlap(t['review_crop_box'],g['box'])>=.5};assert len(names)==1;actors[next(iter(names))].append(r)
out=[]
for name,rr in actors.items():
 members={r['detection_id']for r in rr}
 with closing(sqlite3.connect(D))as c:
  c.row_factory=sqlite3.Row;identity=c.execute("SELECT identity_id FROM identities WHERE name=? AND subject_type='Cat' AND active=1",(name,)).fetchone()[0];before={r['detection_id']:dict(r)for r in c.execute('SELECT * FROM clip_detections')};images={r[0]:sha(r[1])for r in c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence')}
 with patch.object(identity_analysis,'prepare_detections',side_effect=AssertionError('Rescoring accepted ID'))as score:
  after=assign_identity(D,39336,identity,'Cat',detection_id=rr[0]['detection_id'],path_key=rr[0].get('path_key'));assert score.call_count==0
 assert all(r['confirmed']and r['subject_type']=='Cat'and r['identity_id']==identity for r in after if r['detection_id']in members)
 with closing(sqlite3.connect(D))as c:
  c.row_factory=sqlite3.Row;after={r['detection_id']:dict(r)for r in c.execute('SELECT * FROM clip_detections')};assert all(after[k]==v for k,v in before.items()if k not in members);assert images=={r[0]:sha(r[1])for r in c.execute('SELECT detection_id,crop_jpeg FROM identity_evidence')}
 out.append(dict(name=name,type='Cat',crops=len(members),confirmations=1,other_animals_unchanged=True,rescoring=0))
with sqlite3.connect(D)as c:assert c.execute('SELECT 1 FROM clip_reviews WHERE catalog_id=39336').fetchone()
result=dict(passed=True,clip_number='263300050',actions=out,confirmations=3,animal_crops=6);(P/'evidence/named-confirmations.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
