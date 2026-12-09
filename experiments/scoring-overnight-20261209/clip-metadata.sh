set -eu
python3 - <<'PY'
from pathlib import Path
import sqlite3,json,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/scoring-overnight-20261209')
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
 db.row_factory=sqlite3.Row;rows=[dict(r)for r in db.execute("SELECT l.token,l.catalog_id,l.owner,l.status,l.accepted_at,c.device_name_snapshot,c.duration_ms FROM pc_helper_leases l JOIN clips c ON c.id=l.catalog_id WHERE l.status='accepted'AND l.accepted_at>=? ORDER BY l.accepted_at",(1796781600,))]
(P/'clip-metadata.json').write_text(json.dumps(dict(captured_utc=time.time(),accepted=rows),indent=2));print('Bounded accepted-clip metadata saved read-only')
PY
