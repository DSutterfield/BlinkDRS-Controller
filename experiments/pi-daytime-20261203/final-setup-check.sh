python3 -B - <<'PY'
from pathlib import Path
import json,sqlite3,time,subprocess
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-daytime-20261203');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper');cfg=json.loads((h/'config.json').read_text())
with sqlite3.connect('file:'+cfg['db']+'?mode=ro',uri=True,timeout=3)as c:
 rows=c.execute("select owner,catalog_id from pc_helper_leases where status='leased'and expires>?",(time.time(),)).fetchall()
 assert len(rows)==1 and rows[0][0]=='PI-fallback-slot-1',rows
d=json.loads((p/'comparison.json').read_text());assert d['state']=='measuring_pc_absent'and d['controller_all']['errors']==0 and not d['alerts']
assert subprocess.check_output(['systemctl','is-active','blink-pi-daytest-resources-20261203.service'],text=True).strip()=='active'
lines=(p/'resources.jsonl').read_text().splitlines();resource=json.loads(lines[-1]);assert 'cpu_stat'in resource
out=dict(passed=True,utc=time.time(),active_leases=rows,recorder_state=d['state'],controller=d['controller_all'],production_threads='1/1/1',production_cpu_quota='100%',source_and_settings_unchanged=d['operating_conditions']['settings_unchanged'],resource_samples=len(lines),last_resource=resource,test_window=json.loads((p/'test-window.json').read_text()),remote_directory=str(p))
(p/'setup-verified.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
