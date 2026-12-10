set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import time,json,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-prepi-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');assert not M.exists();assert not(P/'drain-started-attempt3.json').exists()
lease=dict(expires_utc=time.time()+180,purpose='Dell pre-Pi profiling20261210');(P/'guard-lease.json').write_text(json.dumps(lease));(P/'drain-started-attempt3.json').write_text(json.dumps(dict(utc=time.time(),retained_inflight_work=True)))
with M.open('x')as f:f.write('Dell pre-Pi profiling20261210\n')
PY
sudo -n install -o root -g root -m 0644 /home/dan/BlinkDVR/.deployment-checks/dell-prepi-20261210/guard.service /etc/systemd/system/blink-dell-prepi-guard-20261210.service
sudo -n systemctl daemon-reload
sudo -n systemctl enable --now blink-dell-prepi-guard-20261210.service
