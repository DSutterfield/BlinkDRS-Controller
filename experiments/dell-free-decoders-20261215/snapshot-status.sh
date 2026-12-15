set -eu
python3 - <<'PY'
from pathlib import Path
import json
p=Path('/home/dan/BlinkDVR/.deployment-checks/dell-free-decoders-20261215/snapshot-status.json');print(p.read_text()if p.exists()else json.dumps(dict(state='starting')))
PY
