set -eu
python3 -B - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/packaged-renderer-20261129');b='http://127.0.0.1:'+(P/'api-port.txt').read_text().strip();out=[]
for i in range(24):
 t=time.monotonic();h=json.load(urlopen(b+'/api/v1/health',timeout=5));r=json.load(urlopen(b+'/api/v1/clips/sync',timeout=5));assert h['status']=='ok'and r['total']==6 and 0<=r['unreviewed_total']<=6;out.append(dict(seconds=time.monotonic()-t,pending=r['unreviewed_total']));time.sleep(.5)
(P/'evidence/validation-polling.json').write_text(json.dumps(dict(passed=True,samples=out,max_seconds=max(x['seconds']for x in out)),indent=2));print('24 controller health/sync polls passed')
PY

