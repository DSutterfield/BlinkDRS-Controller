set -eu
python3 - <<'PY'
from pathlib import Path
import json,time,subprocess,hashlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');q=json.loads((P/'qualification.json').read_text());assert q['passed'] and q['all_three_outputs_exact'];assert not M.exists()
with M.open('x')as f:f.write('BlinkDRS Catio scoring 20261209\n')
(P/'drain-started.json').write_text(json.dumps(dict(utc=time.time(),reason='Idle-only paired cache rollout; existing leases and completed packets preserved')))
print('New claims paused; in-flight work remains running')
PY
