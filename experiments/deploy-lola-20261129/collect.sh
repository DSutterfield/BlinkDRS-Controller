set -eu
python3 -B - <<'PY'
from pathlib import Path
import zipfile,json
P=Path('/home/dan/BlinkDVR/.deployment-checks/deploy-lola-20261129')
with zipfile.ZipFile(P/'deployment-evidence.zip','w',zipfile.ZIP_DEFLATED)as z:
 for f in (P/'evidence').glob('*.json'):
  if f.name=='postflight.json':
   d=json.loads(f.read_text());d['latest']=[{k:r.get(k)for k in('clip_number','captured_at','analysis_state')}for r in d['latest']];d['reviews']=[{k:r.get(k)for k in('clip_number','stable')}for r in d['reviews']];z.writestr('evidence/'+f.name,json.dumps(d,indent=2))
  else:z.write(f,'evidence/'+f.name)
 for n in('packaged-confirmations.json','quality.json'):z.write(P/'postreview/evidence'/n,'postreview/'+n)
 for f in (P/'retry-crops').glob('*.jpg'):z.write(f,'retry-crops/'+f.name)
print('Bounded evidence packed; credentials, catalog backups and galleries excluded')
PY
