"""Read publication semantics from private run catalogs after analysis ends."""
import json,sqlite3
from pathlib import Path
p=Path(__file__).resolve().parent
for run in p.glob('profile-*'):
 if not run.is_dir()or not(run/'result.json').exists():continue
 result=json.loads((run/'result.json').read_text())
 if not result['passed']or not(run/'catalog.sqlite').exists():continue
 with sqlite3.connect((run/'catalog.sqlite').resolve().as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;tables={r[0]for r in c.execute("select name from sqlite_master where type='table'")};rows=[]
  for r in c.execute('''select d.detection_id,e.detection_key,d.subject_type,d.identity_id,d.confirmed,i.name
   from clip_detections d left join identity_evidence e using(detection_id)
   left join identities i using(identity_id)where d.catalog_id=? order by e.detection_key,d.detection_id''',(result['catalog_id'],)):
   row=dict(r);did=row.pop('detection_id')
   row['working_identity']=c.execute('select identity_id from identity_working where detection_id=?',(did,)).fetchone()
   row['working_identity']=row['working_identity'][0]if row['working_identity']else None
   path=c.execute('select path_key from identity_path_members where detection_id=?',(did,)).fetchone();row['path_key']=path[0]if path else None
   for table in('cat_review_cache','dog_review_cache'):
    if table in tables:
     hint=c.execute('select proposal from '+table+' where detection_id=?',(did,)).fetchone();row[table]=json.loads(hint[0])if hint else None
   row['candidates']=[dict(v)for v in c.execute('select identity_id,rank,score,method from identity_candidates where detection_id=? order by rank,identity_id',(did,))]
   rows.append(row)
 (run/'review-state.json').write_text(json.dumps(rows))


