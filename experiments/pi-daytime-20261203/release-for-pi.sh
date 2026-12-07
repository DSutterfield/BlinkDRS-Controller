python3 -B - <<'PY'
from pathlib import Path
import json,sqlite3,time
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-daytime-20261203');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper');c=json.loads((p/'control.json').read_text());marker=h/'claims-paused';cfg=json.loads((h/'config.json').read_text())
assert marker.read_text()==c['marker_text']
with sqlite3.connect('file:'+cfg['db']+'?mode=ro',uri=True,timeout=3)as db:
 assert not db.execute("select 1 from pc_helper_leases where status='leased'and expires>?",(time.time(),)).fetchone(),'Current jobs not drained'
marker.unlink();(p/'pi-only-start.json').write_text(json.dumps(dict(utc=time.time(),windows_online=True,helper_pause_hours=3,threads='1/1/1')))
print('Claims released to Pi; Windows remains online; normal PC-absence grace applies')
PY
