python3 -B - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,hashlib,subprocess,time
r=Path('/home/dan/BlinkDRS-Controller');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper');p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-throughput-20261202/overnight-20261202')
cfg=json.loads((h/'config.json').read_text());sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert len(cfg['source_sha256'])==171 and all(sha(r/n)==v for n,v in cfg['source_sha256'].items())
assert cfg['source_sha256']==json.loads((r/'.pi-standby-policy.json').read_text())['source_sha256']
assert sha(r/'pi_fallback_worker.py')=='e1be7d893176e0debcaf0c013081b3233bc3e9ed960a88e94e19ec53b1a8f9e0'
assert subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','CPUQuotaPerSecUSec','--value'],text=True).strip()=='1s'
assert not(h/'claims-paused').exists()
assert subprocess.run(['systemctl','is-active','blink-pi-overnight-20261201.service'],capture_output=True).returncode!=0
about=json.load(urlopen('http://127.0.0.1:8000/api/v1/about',timeout=3));assert about['version']=='1.2.135'
before=dict(utc=time.time(),about=about,production_sha={str(q):sha(q)for q in(r/'pi_fallback_worker.py',r/'pi_standby_supervisor.py',r/'.pi-standby-policy.json',h/'config.json')},service_pids={u:subprocess.check_output(['systemctl','show',u,'-p','MainPID','--value'],text=True).strip()for u in('blink-dvr.service','blink-identity.service','blink-pi-standby.service')})
p.mkdir(parents=True,exist_ok=False);(p/'preflight.json').write_text(json.dumps(before,indent=2));print(json.dumps(dict(prepared=str(p),production_unchanged=True,source_pins=171,about=about)))
PY
