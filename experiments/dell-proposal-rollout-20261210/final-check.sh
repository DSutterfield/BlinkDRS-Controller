set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,subprocess,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-proposal-rollout-20261210');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');assert not(H/'claims-paused').exists();c=json.loads((H/'config.json').read_text());assert c['prepared_identity_scoring']is True and c['validation_frame_cache_mb']==128 and c['max_slots']==3
services={n:dict(l.split('=',1)for l in subprocess.check_output(['systemctl','show',n,'-p','ActiveState','-p','MainPID'],text=True).splitlines())for n in('blink-dvr','blink-identity','blink-pi-standby','smbd')};assert all(v['ActiveState']=='active'for v in services.values())
api={}
for ep in('health','about','liveview/status','liveview/recording'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 api[ep]=dict(seconds=time.monotonic()-t,**{k:v[k]for k in('status','version','date_updated','active','state')if k in v})
assert api['health']['status']=='ok'and api['about']['version']=='1.2.139'
out=dict(passed=True,utc=time.time(),claims_paused=False,prepared_identity_scoring=True,validation_frame_cache_mb=128,services=services,api=api)
(P/'final-pi-check.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
