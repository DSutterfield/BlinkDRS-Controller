set -eu
python3 -B - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/deploy-lola-20261129');last=None
for _ in range(360):
 j=json.load(urlopen('http://127.0.0.1:8000/api/v1/clips/catalog/40078/analysis',timeout=30));(P/'evidence/retry-progress.json').write_text(json.dumps(dict(utc=time.time(),response=j),indent=2))
 sig=json.dumps(j,sort_keys=True)
 if sig!=last:print(sig,flush=True);last=sig
 if j.get('state')in('done','failed'):
  (P/'evidence/retry-terminal.json').write_text(json.dumps(dict(utc=time.time(),response=j),indent=2));break
 time.sleep(10)
else:raise RuntimeError('Monitor expired; do not requeue')
PY
