set -eu
python3 - <<'PY'
from pathlib import Path
import os
assert os.path.ismount('/home/dan/BlinkDVR')
p=Path('/home/dan/BlinkDVR/.deployment-checks/scoring-overnight-20261209');p.mkdir(mode=0o700,exist_ok=False)
assert not Path('/etc/systemd/system/blink-scoring-overnight-20261209.service').exists()
PY
