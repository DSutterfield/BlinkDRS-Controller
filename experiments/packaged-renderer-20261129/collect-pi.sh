set -eu
python3 -B - <<'PY'
from pathlib import Path
import zipfile,json
P=Path('/home/dan/BlinkDVR/.deployment-checks/packaged-renderer-20261129');names=['packaged-confirmations.json','quality.json','candidate-polling.json','validation-polling.json','polling-provenance.json','standby-check.json','live-pi.json','recording-health.json','published-load-validation.json','cleanup.json'];found=[]
with zipfile.ZipFile(P/'pi-evidence.zip','w',zipfile.ZIP_DEFLATED)as z:
 for n in names:
  f=P/'evidence'/n
  if f.exists():z.write(f,'evidence/'+n);found.append(n)
print(json.dumps(found))
PY
