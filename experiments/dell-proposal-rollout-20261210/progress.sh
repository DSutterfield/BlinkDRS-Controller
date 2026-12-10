set -eu
python3 - <<'PY'
from pathlib import Path
import json,sqlite3,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-proposal-rollout-20261210')
for n in ['live-start.json','live-finish.json','live-safety-alert.json','live-observer-error.json']:
 if(P/n).exists():
  v=json.loads((P/n).read_text());print(n,{k:v[k]for k in v if k not in('baseline','final','traceback')})
p=P/'live-samples.jsonl'
if p.exists():
 rows=[json.loads(l)for l in p.read_text().splitlines()];last=rows[-1]
 print('samples',len(rows),'age',round(time.time()-last['utc'],1),'active',[(v['kind'],v['pid'],int(v['limits']['memory.current'])//1048576)for v in last['processes']],'api_ms',{k:round(v['seconds']*1000,1)for k,v in last['api'].items()},'overlap',sum(any(p['kind']=='commit'for p in r['processes'])and any(p['kind']=='claim'for p in r['processes'])for r in rows))
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
 print('leases',list(db.execute("SELECT catalog_id,status,round(expires-?) FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),time.time()))))
PY
