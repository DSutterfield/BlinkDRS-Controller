set -eu
python3 -B - <<'PY'
from pathlib import Path
from urllib.request import urlopen,Request
import json
P=Path('/home/dan/BlinkDVR/.deployment-checks/packaged-renderer-20261129');b='http://127.0.0.1:'+(P/'api-port.txt').read_text().strip();s=json.load(urlopen(b+'/offline/state'));assert len(s['actions'])==14 and s['guard']['prepare_calls']==0
for cid in (40019,34446):
 if cid not in s['explicit']:json.load(urlopen(Request(b+'/api/v1/clips/catalog/'+str(cid)+'/review',data=b'{}',headers={'Content-Type':'application/json'},method='PUT')))
r=json.load(urlopen(b+'/offline/finished'));print(json.dumps({k:v for k,v in r.items()if k!='actions'}))
PY
