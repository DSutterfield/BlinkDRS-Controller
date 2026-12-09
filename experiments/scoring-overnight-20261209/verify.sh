set -eu
python3 - <<'PY'
from pathlib import Path
import json,time,subprocess,hashlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/scoring-overnight-20261209');v=json.loads((P/'setup.json').read_text());r=json.loads((P/'last-sample.json').read_text());assert time.time()-r['utc']<180 and r['health_ok'];assert subprocess.check_output(['systemctl','is-active','blink-scoring-overnight-20261209'],text=True).strip()=='active'
assert hashlib.sha256((P/'observer.py').read_bytes()).hexdigest()==v['observer_sha256'];assert hashlib.sha256(Path('/etc/systemd/system/blink-scoring-overnight-20261209.service').read_bytes()).hexdigest()==v['service_sha256']
c=json.loads(Path('/home/dan/.local/share/BlinkDRS/pc-helper/config.json').read_text());assert c['prepared_identity_scoring']is True and c['validation_frame_cache_mb']==128 and c['validation_cache_audit_directory']==str(P/'cache-audit')
for u,old in v['production_services'].items():assert subprocess.check_output(['systemctl','show',u,'-p','MainPID','-p','NRestarts','-p','ActiveState'],text=True)==old
print('Fresh healthy observer; source/service hashes exact; production PIDs unchanged; audit logging owned and bounded by cutoff')
PY
