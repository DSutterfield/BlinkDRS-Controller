set -eu
python3 - <<'PY'
from pathlib import Path
import json,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-wait-20261214');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused')
print(json.dumps({'claims_pause_exists':M.exists(),'markers':{n:json.loads((P/n).read_text()) for n in ('drain-started.json','resume.json','guard-result.json') if(P/n).exists()},'units':subprocess.run(['systemctl','is-active','blink-dell-thread-wait-guard-20261214.service','blink-dell-thread-wait-recognition-20261214.service','blink-dell-thread-wait-snapshot-20261214.service'],capture_output=True,text=True).stdout}))
PY
