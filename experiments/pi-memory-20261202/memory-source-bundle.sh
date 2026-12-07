python3 -B - <<'PY'
from pathlib import Path
import json,hashlib,zipfile
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-memory-20261202');r=Path('/home/dan/BlinkDRS-Controller');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper')
assert json.loads((p/'paired-deploy/deployed.json').read_text())['passed']
pins=json.loads((h/'config.json').read_text())['source_sha256'];assert len(pins)==171
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
pins.update({name:sha(r/name)for name in('pi_fallback_worker.py','pi_standby_supervisor.py')})
for name,digest in pins.items():assert Path(name).name==name and sha(r/name)==digest
manifest=dict(controller='1.2.135',helper='1.0.63',worker='1.0.2',supervisor='1.0.2',date_updated='2026-12-02',source_sha256=pins,contains_recordings_catalogs_credentials_or_weights=False)
with zipfile.ZipFile(p/'tested-memory-source-20261202.zip','w',compression=zipfile.ZIP_DEFLATED)as archive:
 for name in sorted(pins):archive.write(r/name,'source/'+name)
 archive.writestr('manifest.json',json.dumps(manifest,indent=2))
(p/'tested-memory-source-manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(dict(files=len(pins),zip_sha256=sha(p/'tested-memory-source-20261202.zip'))))
PY
