set -eu
python3 -B - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,hashlib,subprocess,shlex
P=Path('/home/dan/BlinkDVR/.deployment-checks/packaged-renderer-20261129');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller');c=json.loads((H/'config.json').read_text());assert c['enabled']and c['max_slots']==3 and c['version']=='1.0.53';assert hashlib.sha256((H/'config.json').read_bytes()).hexdigest()==Path('/home/dan/BlinkDVR/.deployment-checks/renderer-full-20261129/live-config-sha256.txt').read_text()
for n,h in c['source_sha256'].items():assert hashlib.sha256((R/n).read_bytes()).hexdigest()==h
services={}
for u in ('blink-dvr.service','blink-identity.service','blink-pi-standby.service'):
 s=subprocess.check_output(['systemctl','show',u,'-p','MainPID','-p','NRestarts','-p','ActiveState'],text=True);assert 'ActiveState=active'in s and 'NRestarts=0'in s;services[u]=s
 if u!='blink-pi-standby.service':
  env=dict(x.split('=',1)for x in shlex.split(subprocess.check_output(['systemctl','show',u,'-p','Environment','--value'],text=True)));assert all(env.get(n)=='0'for n in ('BLINK_POSSIBLE_ID_ZOOM','BLINK_SHADOW_ADJUSTMENT','BLINK_MOTION_PRESENCE_DISCOVERY'))
h=json.load(urlopen('http://127.0.0.1:8000/api/v1/health',timeout=20));assert h['status']=='ok'
out=dict(passed=True,source_pins=len(c['source_sha256']),slots=3,excluded_features_off=True,services=services,cloud_reachable=h.get('blink_cloud_reachable'));(P/'evidence/live-pi.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY


