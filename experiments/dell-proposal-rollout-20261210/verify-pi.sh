set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,hashlib,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-proposal-rollout-20261210');R=Path('/home/dan/BlinkDRS-Controller');old=json.loads(Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209/pi-runtime.json').read_text());c=json.loads(Path('/home/dan/.local/share/BlinkDRS/pc-helper/config.json').read_text())
assert len(old['files'])==175 and all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h['sha256']for n,h in old['files'].items())
assert c['prepared_identity_scoring']is True and c['validation_frame_cache_mb']==128 and c['max_slots']==3
with urlopen('http://127.0.0.1:8000/api/v1/about',timeout=3)as r:a=json.load(r)
assert a['version']=='1.2.139'and a['date_updated']=='2026-12-09'
o=dict(passed=True,utc=time.time(),source_files_unchanged=175,controller_version=a['version'],prepared_identity_scoring=True,validation_frame_cache_mb=128,max_slots=3)
(P/'pi-current-proof.json').write_text(json.dumps(o,indent=2));print(json.dumps(o))
PY
