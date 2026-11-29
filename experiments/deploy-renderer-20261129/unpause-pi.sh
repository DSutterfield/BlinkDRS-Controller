set -eu
python3 -B - <<'PY'
from pathlib import Path
import json,time
P=Path('/home/dan/BlinkDRS-offline/deploy-renderer-20261129').resolve();H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');s=json.loads((P/'helpers-restarted.json').read_text());assert s['version']=='1.0.56'and len(s['slots'])==3 and all(r['alive']for r in s['slots'].values());cfg=json.loads((H/'config.json').read_text());assert cfg['enabled']and cfg['max_slots']==3 and cfg['version']=='1.0.56';(H/'claims-paused').unlink();(P/'evidence/claims-resumed.json').write_text(json.dumps(dict(utc=time.time(),three_pc_slots_ready=True)));print('Released new work to the three updated PC slots')
PY
