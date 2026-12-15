set -eu
sudo -n systemd-run --quiet --collect --unit=blink-dell-free-decoders-recognition-20261215 --uid=dan -p CPUQuota=100% -p MemoryMax=1024M -p MemorySwapMax=0 -p TimeoutStopSec=5 -p Nice=19 -p IOWeight=1 -p RuntimeMaxSec=3600 /home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B /home/dan/BlinkDVR/.deployment-checks/dell-free-decoders-20261215/qualification-cache-retry1/qualify.py

python3 - <<'PY'
from pathlib import Path
import json,time
Path('/home/dan/BlinkDVR/.deployment-checks/dell-free-decoders-20261215/qualification-cache-retry1/qualification-launched.json').write_text(json.dumps(dict(utc=time.time(),unit='blink-dell-free-decoders-recognition-20261215.service')))
PY
