set -eu
sudo -n python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time,sqlite3,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-detail-core-20261214');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');assert M.read_text()=='Dell detail core comparison20261214\n';t=P/'guard-lease.partial';t.write_text(json.dumps(dict(expires_utc=time.time()+180,purpose='Dell detail core comparison20261214')));os.replace(t,P/'guard-lease.json')
with __import__('contextlib').closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3))as db:active=[r[0]for r in db.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
R=Path('/var/lib/blinkdrs-verifier');g=json.loads((R/'gateway.json').read_text());private=[]
for f in(R/'inputs/jobs').glob('*.json'):
 try:
  j=json.loads(f.read_text());sf=R/'state'/(j['job_id']+'.json')
  if j['binding'].get('pilot_id')==g['pilot_id']and sf.exists()and json.loads(sf.read_text()).get('state')=='leased':private.append(j['binding']['catalog_id'])
 except FileNotFoundError:pass
guard=json.loads((R/'continuous-health.json').read_text());out=dict(active=active,private_active=private,guard_ready=guard['ready']and time.time()<guard['valid_until'],utc=time.time())
for ep in ['health','liveview/status','liveview/recording']:
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 out[ep]={k:v.get(k)for k in(['status']if ep=='health'else['active','state'])}
print(json.dumps(out))
PY
