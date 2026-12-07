python3 -B - <<'PY'
from pathlib import Path
import json,subprocess,hashlib,time
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-throughput-20261202/overnight-20261202');before=json.loads((p/'preflight.json').read_text())
print(subprocess.check_output(['systemctl','show','blink-pi-overnight-20261202.service','-p','ActiveState','-p','SubState','-p','User','-p','MainPID','-p','ControlGroup','-p','CPUQuotaPerSecUSec','-p','Nice'],text=True))
assert all(hashlib.sha256(Path(q).read_bytes()).hexdigest()==v for q,v in before['production_sha'].items())
for u,pid in before['service_pids'].items():assert subprocess.check_output(['systemctl','show',u,'-p','MainPID','--value'],text=True).strip()==pid
if(p/'monitor-error.json').exists():raise RuntimeError((p/'monitor-error.json').read_text())
d=json.loads((p/'comparison.json').read_text())
print(json.dumps({k:d[k]for k in('state','updated_utc','offline_hours','offline_completed','analysis_failures','controller_all','alerts','operating_conditions')}))
print('BASELINES',json.dumps([v['baseline']for v in d['baseline_comparisons']]))
print('Production source/config/policy/PIDs unchanged; one-thread analysis retained')
PY
