set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import time,json,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-analysis-profile-20261214');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');assert not M.exists();assert not(P/'drain-started.json').exists()
lease=dict(expires_utc=time.time()+180,purpose='Dell analysis profiling20261214');(P/'guard-lease.json').write_text(json.dumps(lease));(P/'drain-started.json').write_text(json.dumps(dict(utc=time.time(),retained_inflight_work=True)))
with M.open('x')as f:f.write('Dell analysis profiling20261214\n')
PY
sudo -n install -o root -g root -m 0644 /home/dan/BlinkDVR/.deployment-checks/dell-analysis-profile-20261214/guard.service /etc/systemd/system/blink-dell-analysis-guard-20261214.service
sudo -n systemctl daemon-reload
sudo -n systemctl enable --now blink-dell-analysis-guard-20261214.service
