set -eu
python3 - <<'PY'
from pathlib import Path
import json,hashlib,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-proposal-contention-20261214');old=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214');R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper')
assert not(H/'claims-paused').exists(),'Another drain is active'
assert not P.exists(),'Private task root already exists'
snapshot=json.loads((old/'snapshot.json').read_text());base=old/'catalog-frozen.sqlite';assert base.stat().st_size==1827598336 and base.stat().st_mode&0o222==0
for n,h in snapshot['source_pins'].items():assert hashlib.sha256((R/n).read_bytes()).hexdigest()==h,n
P.mkdir();(P/'snapshot.json').write_text(json.dumps(snapshot));(P/'snapshot-status.json').write_text(json.dumps(dict(state='complete',reused_frozen_catalog=True,base=str(base),full_quick_check_completed=False)))
print('New private Pi task prepared; immutable snapshot reused; no claims changed')
PY
