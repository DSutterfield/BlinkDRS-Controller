set -eu
python3 - <<'PY'
from pathlib import Path
import json,time
p=Path('/home/dan/BlinkDVR/.deployment-checks/frame-cache-pilot-20261209');q=json.loads((p/'qualification-status.json').read_text());out={'utc':time.time(),'qualification_phase':q['phase'],'qualification_results':len(q['results']),'qualification_error':q.get('error'),'pilot_complete':(p/'pilot/complete.json').exists()}
if(p/'pilot/guard-result.json').exists():out['guard']=json.loads((p/'pilot/guard-result.json').read_text())
print(json.dumps(out))
PY
