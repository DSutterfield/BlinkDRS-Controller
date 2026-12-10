set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time,sqlite3
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-proposal-rollout-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');assert M.read_text()=='Dell proposal rollout20261210\n';assert json.loads((P/'guard-lease.json').read_text())['expires_utc']>time.time()+30
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as c:n=c.execute("SELECT count(*) FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),)).fetchone()[0]
v=dict(active=n)
for ep in('health','liveview/status','liveview/recording'):
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:a=json.load(r)
 v[ep]={k:a.get(k)for k in('status','active','state')}
print(json.dumps(v))
PY
