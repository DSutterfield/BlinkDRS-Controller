from pathlib import Path
import sqlite3,json

def review(db,cid):
 with sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True)as c:
  c.row_factory=sqlite3.Row;tables={r[0]for r in c.execute("select name from sqlite_master where type='table'")};result=[]
  for r in c.execute('SELECT d.detection_id,e.detection_key,d.subject_type,d.identity_id,d.confirmed,i.name FROM clip_detections d LEFT JOIN identity_evidence e USING(detection_id) LEFT JOIN identities i USING(identity_id) WHERE d.catalog_id=? ORDER BY e.detection_key,d.detection_id',(cid,)):
   row=dict(r);did=row.pop('detection_id');working=c.execute('SELECT identity_id FROM identity_working WHERE detection_id=?',(did,)).fetchone();row['working_identity']=working[0]if working else None
   path=c.execute('SELECT path_key FROM identity_path_members WHERE detection_id=?',(did,)).fetchone();row['path_key']=path[0]if path else None
   row['candidates']=[dict(x)for x in c.execute('SELECT identity_id,rank,score,method FROM identity_candidates WHERE detection_id=? ORDER BY rank,identity_id',(did,))]
   for table in('cat_review_cache','dog_review_cache'):
    if table in tables:
     hint=c.execute('SELECT proposal FROM '+table+' WHERE detection_id=?',(did,)).fetchone();row[table]=json.loads(hint[0])if hint else None
   result.append(row)
  return result
