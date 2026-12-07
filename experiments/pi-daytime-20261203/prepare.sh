python3 -B - <<'PY'
from pathlib import Path
import json,uuid,time,hashlib,subprocess
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-daytime-20261203');r=Path('/home/dan/BlinkDRS-Controller');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper')
assert not(h/'claims-paused').exists()
cfg=json.loads((h/'config.json').read_text());assert len(cfg['source_sha256'])==171
assert all(hashlib.sha256((r/n).read_bytes()).hexdigest()==v for n,v in cfg['source_sha256'].items())
assert subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','CPUQuotaPerSecUSec','--value'],text=True).strip()=='1s'
p.mkdir(exist_ok=False)
(p/'control.json').write_text(json.dumps(dict(marker_text='BlinkDRS Pi-only test 20261203 '+uuid.uuid4().hex+'\n',prepared_utc=time.time(),marker_deadline_utc=time.time()+1800),indent=2))
(p/'preflight.json').write_text(json.dumps(dict(utc=time.time(),production_threads='1/1/1',cpu_quota='100%',source_pins=171,production_sha={str(q):hashlib.sha256(q.read_bytes()).hexdigest()for q in(r/'pi_fallback_worker.py',r/'pi_standby_supervisor.py',r/'.pi-standby-policy.json',h/'config.json')},service_pids={u:subprocess.check_output(['systemctl','show',u,'-p','MainPID','--value'],text=True).strip()for u in('blink-dvr.service','blink-identity.service','blink-pi-standby.service')}),indent=2))
print('Private daytime test directory prepared; production unchanged')
PY
