set -eu
python3 -B - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,hashlib,sqlite3,subprocess,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/deploy-renderer-20261129');P.mkdir(exist_ok=False);Path('/home/dan/BlinkDRS-offline/deploy-renderer-20261129').symlink_to(P,target_is_directory=True);(P/'evidence').mkdir(parents=True,exist_ok=True);R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');cfg=json.loads((H/'config.json').read_text());sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
for n,h in cfg['source_sha256'].items():assert sha(R/n)==h,n
get=lambda n:json.load(urlopen('http://127.0.0.1:8000/api/v1/'+n,timeout=15));health=get('health');about=get('about');view=get('liveview/status');recording=get('liveview/recording');assert health['status']=='ok'and health['blink_cloud_reachable'];assert cfg['max_slots']==3 and cfg['version']=='1.0.53'and about['version']=='1.2.125'
assert not view['active']and recording['state']in('idle','saved'),'Recording/Live View active; wait before cutover'
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True)as c:
 jobs=dict(c.execute('SELECT state,count(*)FROM identity_analysis_jobs GROUP BY state'));leases=c.execute("SELECT catalog_id,owner FROM pc_helper_leases WHERE status='leased'").fetchall();latest=c.execute('SELECT max(id)FROM clips').fetchone()[0]
policy=json.loads((R/'.pi-standby-policy.json').read_text());assert policy['source_sha256']==cfg['source_sha256']
B=P/'backup-pi';B.mkdir(exist_ok=False)
for f,n in((H/'config.json','helper-config.json'),(R/'.pi-standby-policy.json','standby-policy.json'),(R/'pi_fallback_worker.py','pi_fallback_worker.py'),(R/'pi_standby_supervisor.py','pi_standby_supervisor.py')):(B/n).write_bytes(f.read_bytes())
(B/'standby-unit.txt').write_bytes(subprocess.check_output(['systemctl','cat','blink-pi-standby.service']))
out=dict(passed=True,about=about,health=health,jobs=jobs,leases=leases,latest_id=latest,source_pins=len(cfg['source_sha256']),idle=True,pc_slots=3,standby_state=json.loads((H/'pi-fallback/supervisor-status.json').read_text()),utc=time.time())
(P/'evidence/preflight.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
