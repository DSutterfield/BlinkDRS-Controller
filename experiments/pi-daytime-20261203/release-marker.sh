python3 -B - <<'PY'
from pathlib import Path
import json,time
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-daytime-20261203');c=json.loads((p/'control.json').read_text());marker=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused')
if marker.exists():
 assert marker.read_text()==c['marker_text'],'Another operation owns the pause'
 marker.unlink()
(p/'pc-resume-requested.json').write_text(json.dumps(dict(utc=time.time(),marker_absent=not marker.exists())))
print('Owned claim pause cleared; PC helper restart requested')
PY
