set -eu
python3 - <<'PY'
from contextlib import closing
import sqlite3,json,time,subprocess,re
start=1796956091.6188934
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2))as c:
 accepted=c.execute("SELECT COUNT(*)FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?",(start,)).fetchone()[0]
 failed=c.execute("SELECT COUNT(*)FROM identity_analysis_jobs WHERE state='failed'AND updated_at>=datetime(?,'unixepoch')",(start,)).fetchone()[0]
 active=c.execute("SELECT COUNT(*)FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),)).fetchone()[0]
logs=subprocess.check_output(['journalctl','-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby','--since','@'+str(int(start)),'--no-pager','-o','cat'],text=True)
busy=sum(bool(re.search('database.*(?:locked|busy)|SQLITE_BUSY',l,re.I))for l in logs.splitlines())
print(json.dumps(dict(accepted=accepted,new_failed_jobs=failed,active_leases=active,busy_warnings=busy,scoring_retries=logs.count('retrying_fresh_scoring'))))
PY
