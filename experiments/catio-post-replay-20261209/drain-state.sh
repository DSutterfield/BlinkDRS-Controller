set -eu
python3 - <<'PY'
from pathlib import Path
import json,time,sqlite3
from urllib.request import urlopen
p=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper');m=h/'claims-paused'
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as c:n=c.execute("SELECT count(*) FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),)).fetchone()[0]
def api(e):
 with urlopen('http://127.0.0.1:8000/api/v1/'+e,timeout=3)as r:return json.load(r)
print(json.dumps(dict(active=n,pause=m.read_text()if m.exists()else None,liveview=api('liveview/status').get('active'),recording=api('liveview/recording').get('state'),qualification='complete'if json.loads((p/'qualification.json').read_text())['passed']else'not_qualified')))
PY
