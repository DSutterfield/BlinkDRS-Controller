set -eu
python3 -u -B - <<'PY'
from pathlib import Path
from contextlib import closing
import sqlite3,json,time
P=Path('/home/dan/BlinkDRS-offline/deploy-renderer-20261129').resolve();H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');assert(H/'claims-paused').exists()
start=time.monotonic()
while time.monotonic()-start<900:
 with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=10))as c:leases=c.execute("SELECT catalog_id,owner FROM pc_helper_leases WHERE status='leased'").fetchall()
 out=dict(leases=leases,seconds=time.monotonic()-start);(P/'evidence/drain-progress.json').write_text(json.dumps(out))
 if not leases:print('Existing PC jobs finished; no active leases',flush=True);break
 time.sleep(5)
else:raise TimeoutError('Existing live jobs did not drain; do not replace files')
PY
