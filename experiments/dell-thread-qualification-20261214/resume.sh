set -eu
python3 - <<'PY'
from pathlib import Path
import json,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');M=H/'claims-paused';c=json.loads((H/'config.json').read_text());assert c['prepared_identity_scoring']is True and c['validation_frame_cache_mb']==128 and c['max_slots']==3
if M.exists():
 assert M.read_text()=='Dell thread qualification20261214\n';M.unlink()
(P/'resume.json').write_text(json.dumps(dict(utc=time.time(),claims_resumed=True,never_cancelled_work=True)));print('Owned claim pause released; existing three live Dell workers continue')
PY
