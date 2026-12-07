python3 -B - <<'PY'
from pathlib import Path
import json,subprocess,hashlib,time
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-daytime-20261203');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper');before=json.loads((p/'preflight.json').read_text())
assert all(hashlib.sha256(Path(q).read_bytes()).hexdigest()==v for q,v in before['production_sha'].items())
for u,pid in before['service_pids'].items():assert subprocess.check_output(['systemctl','show',u,'-p','MainPID','--value'],text=True).strip()==pid
assert not(h/'claims-paused').exists()
if(p/'monitor-error.json').exists():raise RuntimeError((p/'monitor-error.json').read_text())
d=json.loads((p/'comparison.json').read_text());s=json.loads((h/'pi-fallback/supervisor-status.json').read_text());assert time.time()-s['updated_at']<25 or s['state']=='analyzing'
out=dict(recorder_service=subprocess.check_output(['systemctl','is-active','blink-pi-daytest-recorder-20261203.service'],text=True).strip(),state=d['state'],offline_hours=d['offline_hours'],completed=d['offline_completed'],analysis_failures=d['analysis_failures'],controller=d['controller_all'],settings_unchanged=True,claims_pause_absent=True,production_threads='1/1/1',production_cpu_quota='100%',supervisor=s,alerts=d['alerts'])
(p/'session-check.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
