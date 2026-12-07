python3 -B - <<'PY'
from pathlib import Path
import subprocess,json,time
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-daytime-20261203');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper');c=json.loads((p/'control.json').read_text());marker=h/'claims-paused'
assert not marker.exists()and not(p/'monitor-start.json').exists()
subprocess.run(['/usr/bin/python3','-B',str(p/'test-daytime.py')],check=True)
subprocess.run(['sudo','-n','systemd-run','--unit','blink-pi-daytest-recorder-20261203','--uid=dan','--property=Nice=19','--property=CPUQuota=20%','--property=IOWeight=1','--property=RuntimeMaxSec=18300','/usr/bin/python3','-B',str(p/'pi_daytime_monitor_20261203.py')],check=True)
for _ in range(60):
 if(p/'monitor-error.json').exists():raise RuntimeError((p/'monitor-error.json').read_text())
 if(p/'comparison.json').exists():break
 time.sleep(.5)
assert(p/'comparison.json').exists(),'Recorder did not become ready; no pause introduced'
# Arm the independent marker expiry before introducing the pause.
c['marker_deadline_utc']=time.time()+1800;(p/'control.json').write_text(json.dumps(c,indent=2))
marker.write_text(c['marker_text'])
try:subprocess.run(['sudo','-n','systemd-run','--unit','blink-pi-daytest-pause-guard-20261203','--uid=dan','--property=Nice=19','--property=CPUQuota=5%','--property=RuntimeMaxSec=1900','/usr/bin/python3','-B',str(p/'marker-watch.py')],check=True)
except BaseException:
 if marker.exists()and marker.read_text()==c['marker_text']:marker.unlink()
 raise
(p/'claims-pause-start.json').write_text(json.dumps(dict(utc=time.time(),deadline=c['marker_deadline_utc'])))
print('Recorder running; new claims paused for safe drain, existing jobs continue; expiry armed')
PY
