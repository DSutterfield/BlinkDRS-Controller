set -eu
python3 - <<'PY'
from pathlib import Path
from contextlib import closing
import sys,json,sqlite3
sys.path.insert(0,'/home/dan/BlinkDRS-Controller');from working_identity import resolved_sql
p=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214');meta=json.loads((p/'snapshot.json').read_text());out=dict(copy_validation=meta['copy_validation'],scope=[])
with closing(sqlite3.connect((p/'catalog-frozen.sqlite').as_uri()+'?mode=ro',uri=True))as db:
 for cid in(44055,44053,44058):
  rows=db.execute('SELECT d.confirmed,('+resolved_sql()+'),count(*)FROM clip_detections d WHERE d.catalog_id=?GROUP BY 1,2',(cid,)).fetchall()
  unknown=db.execute('SELECT count(*)FROM clip_unknown_motion WHERE catalog_id=?',(cid,)).fetchone()[0]
  out['scope'].append(dict(catalog_id=cid,confirmed_resolved_counts=rows,unknown_motion=unknown))
print(json.dumps(out))
PY
