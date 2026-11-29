set -eu
python3 -B - <<'PY'
from pathlib import Path
from urllib.request import urlopen,Request
import json
P=Path('/home/dan/BlinkDVR/.deployment-checks/deploy-lola-20261129/postreview');base='http://127.0.0.1:'+(P/'api-port.txt').read_text().strip();plans=json.loads((P/'evidence/review-plan.json').read_text());state=json.load(urlopen(base+'/offline/state'));assert len(state['actions'])==2 and state['guard']['prepare_calls']==0
(P/'evidence/two-windows-confirmations.json').write_text(json.dumps(state,indent=2));done=[]
for plan in plans:
 if any(a['catalog_id']==plan['catalog_id']and set(a['members'])==set(plan['members'])for a in state['actions']):continue
 body=dict(detection_id=plan['selected'],path_key=plan['path_key'],subject_type=plan['kind'],identity_id=plan['identity_id']);req=Request(base+'/api/v1/clips/catalog/'+str(plan['catalog_id'])+'/identities',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'},method='PUT');rows=json.load(urlopen(req,timeout=90));assert all(r['confirmed']for r in rows if r['detection_id']in plan['members']);done.append(plan)
state=json.load(urlopen(base+'/offline/state'));assert len(state['actions'])==21 and len(done)==19 and state['guard']['prepare_calls']==0
(P/'evidence/http-confirmed-plan.json').write_text(json.dumps(done,indent=2))
quality=json.loads((P/'evidence/quality.json').read_text())
for cid in quality['extra_explicit_reviews']:
 assert not state['clips'][str(cid)]['reviewed']
 req=Request(base+'/api/v1/clips/catalog/'+str(cid)+'/review',data=b'{}',headers={'Content-Type':'application/json'},method='PUT');json.load(urlopen(req,timeout=90))
out=json.load(urlopen(base+'/offline/finished'));assert out['passed'];print(json.dumps({k:v for k,v in out.items()if k!='actions'}))
PY
