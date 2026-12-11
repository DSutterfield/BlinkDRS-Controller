set -eu
python3 - <<'PY'
from pathlib import Path
import json,sqlite3,time
from contextlib import closing
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused')
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3))as c:active=[r[0]for r in c.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
heavy=False
for proc in Path('/proc').iterdir():
 if not proc.name.isdigit():continue
 try:
  args=(proc/'cmdline').read_bytes().split(b'\0')
  if not any(a.endswith(b'pc_helper_bridge.py')for a in args[:4]):continue
  group=Path('/sys/fs/cgroup')/(proc/'cgroup').read_text().split('0::',1)[1].strip().lstrip('/')
  if(group/'cpu.max').read_text().strip()=='100000 100000':heavy=True
 except(OSError,IndexError):pass
print(json.dumps(dict(publication_capture_ready=(P/"publication-capture-ready.json").exists(),live_heavy_active=heavy,utc=time.time(),state=json.loads((P/'state.json').read_text())if(P/'state.json').exists()else{},pi_result=json.loads((P/'pi-result.json').read_text())if(P/'pi-result.json').exists()else None,observer=json.loads((P/'pi-observer-result.json').read_text())if(P/'pi-observer-result.json').exists()else None,paused_any=M.exists(),paused_owned=M.exists()and M.read_text()=='Pi broader shadow reference20261210\n',active=active)))
PY
