set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time,sqlite3,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-proposal-rollout-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');assert M.read_text()=='Dell proposal rollout20261210\n';t=P/'guard-lease.partial';t.write_text(json.dumps(dict(expires_utc=time.time()+300,purpose='Dell proposal rollout20261210')));os.replace(t,P/'guard-lease.json')
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:active=[r[0]for r in db.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
out=dict(active=active,utc=time.time())
for ep in ['health','liveview/status','liveview/recording']:
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 out[ep]={k:v.get(k)for k in(['status']if ep=='health'else['active','state'])}
print(json.dumps(out))
PY
