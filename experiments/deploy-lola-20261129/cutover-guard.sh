set -eu
python3 -B - <<'PY'
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import json,hashlib,sqlite3
P=Path('/home/dan/BlinkDRS-offline/deploy-lola-20261129').resolve();assert json.loads((P/'evidence/rollback-verified.json').read_text())['passed'];assert hashlib.sha256((P/'release.zip').read_bytes()).hexdigest()=='592034bb639625cf1b9bdab573be54ff88054566b17f9bb942bcd94faef3700b'
get=lambda n:json.load(urlopen('http://127.0.0.1:8000/api/v1/'+n,timeout=10));assert not get('liveview/status')['active']and get('liveview/recording')['state']in('idle','saved')
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True))as c:
 assert not c.execute("SELECT 1 FROM pc_helper_leases WHERE status='leased'").fetchone();latest=c.execute('SELECT max(id)FROM clips').fetchone()[0]
busy=[]
for proc in Path('/proc').iterdir():
 if not proc.name.isdigit():continue
 try:args=(proc/'cmdline').read_bytes().decode(errors='replace').split('\0')
 except OSError:continue
 if args and Path(args[0]).name.startswith('python')and any(Path(a).name=='pc_helper_bridge.py'for a in args)and '--root'in args and args[args.index('--root')+1]=='/home/dan/.local/share/BlinkDRS/pc-helper':busy.append(proc.name)
assert not busy,('Old helper RPC still active; wait before replacing source',busy)
out=dict(passed=True,idle=True,no_active_leases=True,no_old_rpc=True,latest_id=latest);(P/'evidence/cutover-guard.json').write_text(json.dumps(out));print(json.dumps(out))
PY
