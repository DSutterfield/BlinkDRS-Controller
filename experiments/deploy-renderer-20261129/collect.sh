set -eu
python3 -B - <<'PY'
from pathlib import Path
import zipfile,json
P=Path('/home/dan/BlinkDRS-offline/deploy-renderer-20261129').resolve();names=['preflight.json','rollback-verified.json','standby-policy-verified.json','drain-progress.json','cutover-guard.json','protected-cutover.json','pi-deployed.json','claims-resumed.json','postflight.json','new-recording.json','analysis-progress.json','private-review-stopped.json','FINAL.json']
with zipfile.ZipFile(P/'deployment-evidence.zip','w',zipfile.ZIP_DEFLATED)as z:
 for n in names:
  f=P/'evidence'/n
  if f.exists():z.write(f,'evidence/'+n)
 for n in ('packaged-confirmations.json','quality.json'):
  z.write(P/'postreview/evidence'/n,'postreview/'+n)
print('Deployment summary metadata packed, excluding credentials/media/catalog backups')
PY
