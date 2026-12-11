set -eu
python3 - <<'PY'
from pathlib import Path
import json,time,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210')
assert not Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused').exists()
assert json.loads((P/'pi-result.json').read_text())['passed']and json.loads((P/'pi-observer-result.json').read_text())['passed']
start=time.time();cfg=dict(start_utc=start,end_utc=start+5400,pi_threads=1,dell_workers=3,observe_only=True)
(P/'live-config.json').write_text(json.dumps(cfg,indent=2))
subprocess.run(['sudo','-n','systemd-run','--quiet','--unit=blink-shadow-loaded-observer-20261210','--uid=dan','-p','CPUQuota=20%','-p','MemoryMax=128M','-p','MemorySwapMax=0','-p','Nice=19','-p','RuntimeMaxSec=92min','/usr/bin/python3','-B',str(P/'loaded_observer.py')],check=True)
print(json.dumps(cfg))
PY
