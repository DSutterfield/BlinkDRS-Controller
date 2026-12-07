python3 -B - <<'PY'
from pathlib import Path
import json,subprocess,hashlib,time
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-throughput-20261202/overnight-20261202')
for name in('pi_overnight_monitor_20261202.py','test-overnight-20261202.py'):compile((p/name).read_text(),name,'exec')
subprocess.run(['/usr/bin/python3','-B',str(p/'test-overnight-20261202.py')],check=True)
assert json.loads((p/'overnight-20261202-regression.json').read_text())['passed']
assert len(json.loads((p/'baselines.json').read_text()))==2
assert not(p/'monitor-start.json').exists()
unit='blink-pi-overnight-20261202.service'
subprocess.run(['sudo','-n','systemd-run','--unit',unit.removesuffix('.service'),'--uid=dan','--property=Nice=19','--property=CPUQuota=20%','--property=IOWeight=1','--property=RuntimeMaxSec=109000','/usr/bin/python3','-B',str(p/'pi_overnight_monitor_20261202.py')],check=True)
(p/'service.json').write_text(json.dumps(dict(unit=unit,scope='system',user='dan',independent_of_pc_and_ssh=True,collector_cpu_quota_percent=20,production_cpu_quota_percent=100,production_threads='1/1/1',recorder_version='1.1.0',date_updated='2026-12-02',utc=time.time(),recorder_sha256=hashlib.sha256((p/'pi_overnight_monitor_20261202.py').read_bytes()).hexdigest()),indent=2))
print((p/'service.json').read_text())
PY
