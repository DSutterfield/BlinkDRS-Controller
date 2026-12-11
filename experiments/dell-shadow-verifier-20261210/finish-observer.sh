set -eu
python3 - <<'PY'
from pathlib import Path
import json,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');(P/'shadow-finished.json').write_text(json.dumps(dict(utc=time.time())))
print('Read-only loaded observer completion requested; production untouched')
PY
