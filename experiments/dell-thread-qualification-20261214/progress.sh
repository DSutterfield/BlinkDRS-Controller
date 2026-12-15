set -eu
sudo -n python3 - <<'PY'
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import sqlite3,json,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214');R=Path('/var/lib/blinkdrs-verifier');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');out=dict(utc=time.time(),owned_pause=(H/'claims-paused').exists()and(H/'claims-paused').read_text()=='Dell thread qualification20261214\n')
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True))as c:
 out['active']=c.execute("select l.catalog_id,c.device_name_snapshot from pc_helper_leases l join clips c on c.id=l.catalog_id where l.status='leased'and l.expires>?",(time.time(),)).fetchall()
 out['recent_accepted']=c.execute("select catalog_id,accepted_at from pc_helper_leases where status='accepted'order by accepted_at desc limit 5").fetchall()
for ep in('health','clips?limit=20','liveview/status','liveview/recording'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as f:v=json.load(f)
 out[ep]=dict(seconds=time.monotonic()-t,**{k:v[k]for k in('status','active','state')if k in v})
v=json.loads((R/'continuous-health.json').read_text());out['continuous_guard']=dict(ready=v['ready'],age=time.time()-v['utc']);print(json.dumps(out))
PY
