set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import time,json,subprocess,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-free-decoders-20261215');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');assert not M.exists();
if(P/'drain-started.json').exists():
 prior=json.loads((P/'drain-started.json').read_text());resumed=json.loads((P/'resume.json').read_text());assert resumed['claims_resumed'] and resumed['utc']>prior['utc'],'Prior drain has not resumed'
 units=['blink-dell-free-decoders-guard-20261214.service','blink-dell-free-decoders-recognition-20261215.service','blink-dell-free-decoders-snapshot-20261215.service']
 for unit in units:
  state=subprocess.run(['systemctl','is-active',unit],capture_output=True,text=True,timeout=10).stdout.strip();assert state in ('inactive','failed','unknown'),(unit,state)
 (P/'drain-started.json').rename(P/('drain-started-completed-'+str(time.time_ns())+'.json'))

lease=dict(expires_utc=time.time()+180,purpose='Dell free decoders20261215');temp=P/'guard-lease.pause.partial';temp.write_text(json.dumps(lease));os.replace(temp,P/'guard-lease.json');(P/'drain-started.json').write_text(json.dumps(dict(utc=time.time(),retained_inflight_work=True)))
with M.open('x')as f:f.write('Dell free decoders20261215\n')
PY
sudo -n install -o root -g root -m 0644 /home/dan/BlinkDVR/.deployment-checks/dell-free-decoders-20261215/guard.service /etc/systemd/system/blink-dell-free-decoders-guard-20261214.service
sudo -n systemctl daemon-reload
sudo -n systemctl enable --now blink-dell-free-decoders-guard-20261214.service
