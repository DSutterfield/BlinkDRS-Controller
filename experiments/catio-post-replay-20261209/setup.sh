set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,hashlib,sqlite3,time,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');P.mkdir(exist_ok=False);R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');c=json.loads((H/'config.json').read_text());assert c['max_slots']==3 and c['validation_frame_cache_mb']==128;assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items())
out={'utc':time.time(),'controller_pins':len(c['source_sha256']),'cache_mb':128,'production':{}}
for e in ['health','about','liveview/status','liveview/recording']:
 with urlopen('http://127.0.0.1:8000/api/v1/'+e,timeout=3)as r:v=json.load(r)
 out[e]={k:v.get(k)for k in(['status','catalog_available','blink_connected']if e=='health'else['version','date_updated']if e=='about'else['active','state'])}
for u in ['blink-dvr','blink-identity','blink-pi-standby','smbd']:out['production'][u]=subprocess.check_output(['systemctl','show',u,'-p','MainPID','-p','NRestarts','-p','ActiveState'],text=True)
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
 db.row_factory=sqlite3.Row;r=db.execute("SELECT token,catalog_id,owner,status,manifest,accepted_at FROM pc_helper_leases WHERE catalog_id=42669 AND status='accepted'ORDER BY accepted_at DESC LIMIT 1").fetchone();assert r;row=dict(r);manifest=json.loads(row.pop('manifest'));(P/'manifest.json').write_text(json.dumps(manifest));(P/'lease.json').write_text(json.dumps(row));out['clip']=row
 out['schema']={n:[r[1]for r in db.execute('PRAGMA table_info('+n+')')]for n in ['identity_analysis_results','clip_detections','identity_evidence']}
(P/'setup.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
PY
