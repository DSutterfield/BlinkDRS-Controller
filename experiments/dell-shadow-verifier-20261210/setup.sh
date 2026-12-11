set -eu
mkdir -p /home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210
python3 - <<'PY'
from urllib.request import urlopen
from pathlib import Path
import json,subprocess,time,sqlite3
for ep in('health','about','liveview/status','liveview/recording','clips?limit=20'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 print(ep,dict(seconds=time.monotonic()-t,**{k:v[k]for k in('status','version','date_updated','active','state')if k in v}))
H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');assert not(H/'claims-paused').exists()
c=json.loads((H/'config.json').read_text());print('settings',{k:c.get(k)for k in('max_slots','bounded_reference_export','prepared_identity_scoring','validation_frame_cache_mb')})
print(subprocess.check_output(['systemctl','is-active','blink-dvr','blink-identity','blink-pi-standby','smbd'],text=True))
PY
