set -eu
python3 -B - <<'PY'
from pathlib import Path
from urllib.request import urlopen,Request
import json,sqlite3,time,hashlib,subprocess,shlex
P=Path('/home/dan/BlinkDRS-offline/deploy-lola-20261129').resolve();H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller');D=Path('/home/dan/BlinkDVR/blink_catalog.db');base='http://127.0.0.1:8000/api/v1'
assert json.loads((P/'evidence/new-recording.json').read_text())['passed']
assert json.loads((P/'postreview/evidence/packaged-confirmations.json').read_text())['passed']
assert not(P/'evidence/retry-enqueued.json').exists(),'Retry already recorded; monitor without requeueing'
cfg=json.loads((H/'config.json').read_text());assert cfg['enabled']and cfg['max_slots']==3 and cfg['version']=='1.0.57'and cfg['route_oriented_locations']and not(H/'claims-paused').exists()
get=lambda n:json.load(urlopen(base+'/'+n,timeout=30));assert get('about')['version']=='1.2.129'
for n,h in cfg['source_sha256'].items():assert hashlib.sha256((R/n).read_bytes()).hexdigest()==h,n
for unit in('blink-dvr.service','blink-identity.service'):
 env=dict(v.split('=',1)for v in shlex.split(subprocess.check_output(['systemctl','show',unit,'-p','Environment','--value'],text=True)));assert env['BLINK_ROUTE_ORIENTED_LOCATIONS']=='1'and all(env[k]=='0'for k in('BLINK_POSSIBLE_ID_ZOOM','BLINK_SHADOW_ADJUSTMENT','BLINK_MOTION_PRESENCE_DISCOVERY'))
with sqlite3.connect(D.as_uri()+'?mode=ro',uri=True)as c:
 cid=c.execute("SELECT catalog_id FROM clip_numbers WHERE clip_number='263320242'").fetchone()[0];assert cid==40078
 job=c.execute('SELECT state,message FROM identity_analysis_jobs WHERE catalog_id=?',(cid,)).fetchone();assert job[0]=='failed',job
 assert not c.execute('SELECT 1 FROM clip_detections WHERE catalog_id=?AND confirmed=1',(cid,)).fetchone(),'Preserve completed human decisions'
 assert not c.execute('SELECT 1 FROM clip_reviews WHERE catalog_id=?',(cid,)).fetchone(),'Clip was already reviewed'
 before=dict(clip_number='263320242',catalog_id=cid,state=job[0],message=job[1],confirmed=0,reviewed=False,utc=time.time())
(P/'evidence/retry-before.json').write_text(json.dumps(before,indent=2))
r=json.load(urlopen(Request(base+'/clips/catalog/40078/analysis',data=b'{}',headers={'Content-Type':'application/json'},method='POST'),timeout=45))
(P/'evidence/retry-enqueued.json').write_text(json.dumps(dict(response=r,utc=time.time(),only_clip='263320242',explicit_user_authorization=True),indent=2));print(json.dumps(r))
PY
