set -eu
python3 -B - <<'PY'
from pathlib import Path
import sqlite3,json,time
P=Path('/home/dan/BlinkDRS-offline/deploy-renderer-20261129').resolve();cut=json.loads((P/'evidence/pi-deployed.json').read_text())['utc']
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True)as c:
 jobs=dict(c.execute('SELECT state,count(*)FROM identity_analysis_jobs GROUP BY state'));accepted=c.execute('SELECT n.clip_number,h.owner,h.accepted_at FROM pc_helper_leases h JOIN clip_numbers n ON n.catalog_id=h.catalog_id WHERE h.accepted_at>? ORDER BY h.accepted_at DESC',(cut,)).fetchall();leased=c.execute("SELECT n.clip_number,h.owner FROM pc_helper_leases h JOIN clip_numbers n ON n.catalog_id=h.catalog_id WHERE h.status='leased'").fetchall();failed=c.execute("SELECT n.clip_number,j.message FROM identity_analysis_jobs j JOIN clip_numbers n ON n.catalog_id=j.catalog_id WHERE j.state='failed' AND julianday(j.updated_at)>julianday(?,'unixepoch')",(cut,)).fetchall()
out=dict(jobs=jobs,accepted=accepted,leased=leased,new_failures=failed,utc=time.time());(P/'evidence/analysis-progress.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
