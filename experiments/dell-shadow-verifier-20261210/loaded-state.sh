set -eu
python3 - <<'PY'
from pathlib import Path
from contextlib import closing
import sqlite3,json
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');cfg=json.loads((P/'live-config.json').read_text())if(P/'live-config.json').exists()else None;problems=[]
if cfg:
 with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2))as c:
  c.row_factory=sqlite3.Row;problems=[dict(r)for r in c.execute("SELECT catalog_id,state,message FROM identity_analysis_jobs WHERE updated_at>=datetime(?,'unixepoch')AND(state='failed'OR(state='queued'AND(lower(message)LIKE'%budget%'OR lower(message)LIKE'%aborted%')))",(cfg['start_utc'],))]
print(json.dumps(dict(stop_requested=(P/'shadow-stop-request.json').exists()or bool(problems),production_problems=problems,progress=json.loads((P/'live-progress.json').read_text())if(P/'live-progress.json').exists()else None)))
PY
