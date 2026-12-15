set -eu
python3 - <<'PY'
from pathlib import Path
import json
p=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214/qualification-status.json');print(p.read_text()if p.exists()else json.dumps(dict(state='starting')))
PY
