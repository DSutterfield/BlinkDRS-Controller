set -eu
python3 -u -B - <<'PY'
from pathlib import Path
import json,sqlite3,time,subprocess
P=Path('/home/dan/BlinkDRS-offline/deploy-lola-20261129').resolve();H=Path('/home/dan/.local/share/BlinkDRS/pc-helper')
assert json.loads((P/'helpers-restarted.json').read_text())['version']=='1.0.57'
for _ in range(90):
 with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True)as c:rows=c.execute("SELECT owner FROM pc_helper_leases WHERE status='leased'").fetchall()
 if rows and all(r[0].startswith('DRS0003-slot-')for r in rows):break
 time.sleep(1)
else:raise RuntimeError('Wait for actual PC claims before restoring standby')
subprocess.run(['sudo','-n','systemctl','start','blink-pi-standby.service'],check=True)
for _ in range(30):
 s=json.loads((H/'pi-fallback/supervisor-status.json').read_text())
 if s['state']=='standby'and not s['model_process_started']:break
 time.sleep(1)
else:raise RuntimeError('Pi standby did not become idle')
print(json.dumps(dict(passed=True,pc_leases=len(rows),standby=s['state'],fallback_model_started=False)))
PY
