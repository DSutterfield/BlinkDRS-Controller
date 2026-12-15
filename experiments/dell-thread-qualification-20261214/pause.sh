set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import time,json,subprocess,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');assert not M.exists();assert not(P/'drain-started.json').exists()
lease=dict(expires_utc=time.time()+180,purpose='Dell thread qualification20261214');temp=P/'guard-lease.pause.partial';temp.write_text(json.dumps(lease));os.replace(temp,P/'guard-lease.json');(P/'drain-started.json').write_text(json.dumps(dict(utc=time.time(),retained_inflight_work=True)))
with M.open('x')as f:f.write('Dell thread qualification20261214\n')
PY
sudo -n install -o root -g root -m 0644 /home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214/guard.service /etc/systemd/system/blink-dell-thread-qualification-guard-20261214.service
sudo -n systemctl daemon-reload
sudo -n systemctl enable --now blink-dell-thread-qualification-guard-20261214.service
