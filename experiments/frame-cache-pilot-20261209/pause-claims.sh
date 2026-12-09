set -eu
python3 - <<'PY'
from pathlib import Path
import json,time,subprocess,hashlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/frame-cache-pilot-20261209');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');q=json.loads((P/'qualification-completion.json').read_text());assert q['error']is None and len(q['results'])==5;assert all(r['passed']and r.get('baseline_quality_exact',True)for r in q['results']);assert not M.exists()
with M.open('x')as f:f.write('BlinkDRS frame cache pilot 20261209\n')
(P/'drain-started.json').write_text(json.dumps(dict(utc=time.time(),reason='Idle-only paired cache rollout; existing leases and completed packets preserved')))
print('New claims paused; in-flight work remains running')
PY
