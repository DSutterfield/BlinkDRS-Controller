set -eu
python3 -B - <<'PY'
from pathlib import Path
from urllib.request import urlopen,Request
import json
P=Path('/home/dan/BlinkDRS-offline/deploy-renderer-20261129/postreview');base='http://127.0.0.1:'+(P/'api-port.txt').read_text().strip();plans=json.loads((P/'evidence/review-plan.json').read_text());state=json.load(urlopen(base+'/offline/state'));assert len(state['actions'])==3
for plan in plans:
 if plan['catalog_id']==40019:continue
 body=dict(detection_id=plan['selected'],path_key=plan['path_key'],subject_type=plan['kind'],identity_id=plan['identity_id']);req=Request(base+'/api/v1/clips/catalog/'+str(plan['catalog_id'])+'/identities',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'},method='PUT');rows=json.load(urlopen(req,timeout=60));assert all(r['confirmed']for r in rows if r['detection_id']in plan['members'])
for cid in (40019,34446):json.load(urlopen(Request(base+'/api/v1/clips/catalog/'+str(cid)+'/review',data=b'{}',headers={'Content-Type':'application/json'},method='PUT')))
r=json.load(urlopen(base+'/offline/finished'));print(json.dumps({k:v for k,v in r.items()if k!='actions'}))
PY

