set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time,sqlite3,subprocess,hashlib,zipfile,re
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-proposal-rollout-20261210');start=json.loads((P/'live-start.json').read_text())['utc'];now=time.time()
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as c:
 c.row_factory=sqlite3.Row
 rows=[dict(r)for r in c.execute("SELECT token,catalog_id,owner,status,accepted_at FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?",(start-3600,))]
 for r in rows:
  j=c.execute('SELECT state,message FROM identity_analysis_jobs WHERE catalog_id=?',(r['catalog_id'],)).fetchone();r['job']=dict(j)if j else None
 failed=[dict(r)for r in c.execute("SELECT catalog_id,state,message,updated_at FROM identity_analysis_jobs WHERE state='failed'AND updated_at>=datetime(?,'unixepoch')",(start,))]
 active=[dict(r)for r in c.execute("SELECT catalog_id,expires FROM pc_helper_leases WHERE status='leased'AND expires>?",(now,))]
 ids=sorted({r['catalog_id']for r in rows}|{43011,43012,43013,43014,43015,43016,43017});metadata=[dict(r)for r in c.execute('SELECT id,device_name_snapshot,duration_ms FROM clips WHERE id IN('+','.join('?'for _ in ids)+')',ids)]
api={}
for ep in('health','about','liveview/status','liveview/recording'):
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 api[ep]={k:v[k]for k in('status','version','date_updated','active','state')if k in v}
text=subprocess.check_output(['journalctl','-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby','--since','@'+str(int(start)),'--no-pager','-o','cat'],text=True)
lines=text.splitlines();warnings=[l for l in lines if re.search('database.*(?:locked|busy)|SQLITE_BUSY',l,re.I)]
out=dict(start=start,utc=now,accepted=rows,active=active,failed=failed,clip_metadata=metadata,api=api,database_busy_count=len(warnings),scoring_retry_count=sum('retrying_fresh_scoring'in l for l in lines),services={n:subprocess.check_output(['systemctl','show',n,'-p','MainPID','-p','ActiveState'],text=True).strip()for n in('blink-dvr','blink-identity','blink-pi-standby','smbd')})
(P/'live-collection.json').write_text(json.dumps(out,indent=2))
names=['live-start.json','live-samples.jsonl','live-collection.json','drain-started.json']+[n for n in('live-finish.json','live-safety-alert.json','live-observer-error.json')if(P/n).exists()]
manifest={n:hashlib.sha256((P/n).read_bytes()).hexdigest()for n in names};(P/'live-evidence-hashes.json').write_text(json.dumps(manifest,indent=2))
with zipfile.ZipFile(P/'live-evidence.zip','w',zipfile.ZIP_DEFLATED)as z:
 for n in names+['live-evidence-hashes.json']:z.write(P/n,n)
print(json.dumps(dict(zip_sha256=hashlib.sha256((P/'live-evidence.zip').read_bytes()).hexdigest(),accepted_since_observer=sum(r['accepted_at']>=start for r in rows),active=[r['catalog_id']for r in active],failed=len(failed),busy=len(warnings),api=api)))
PY
