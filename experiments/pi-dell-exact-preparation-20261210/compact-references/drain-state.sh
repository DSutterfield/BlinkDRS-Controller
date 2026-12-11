set -eu
python3 - <<'PY'
from pathlib import Path
import json,time,sqlite3
from urllib.request import urlopen
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused')
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as c:n=c.execute("SELECT count(*)FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),)).fetchone()[0]
def api(ep):
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:return json.load(r)
print(json.dumps(dict(active=n,pause=M.read_text()if M.exists()else None,liveview=api('liveview/status')['active'],recording=api('liveview/recording')['state'],qualification='complete'if json.loads((P/'qualification.json').read_text())['passed']else'failed')))
PY
