set -eu
sudo -n python3 - <<'PY'
from pathlib import Path
import subprocess,json,hashlib,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/scoring-overnight-20261209');s=json.loads((P/'setup.json').read_text());assert time.time()>s['config']['stop_utc'];assert json.loads((P/'complete.json').read_text())['cutoff_snapshot_written'];assert json.loads((P/'audit-cleanup.json').read_text())['owned_directory_cleared']
unit=Path('/etc/systemd/system/blink-scoring-overnight-20261209.service');assert hashlib.sha256(unit.read_bytes()).hexdigest()==s['service_sha256'];units=('blink-dvr','blink-identity','blink-pi-standby','smbd')
def status():return{u:subprocess.check_output(['systemctl','show',u,'-p','MainPID','-p','ActiveState','-p','NRestarts'],text=True)for u in units}
before=status();subprocess.run(['systemctl','disable','--now',unit.name],check=True);unit.unlink();subprocess.run(['systemctl','daemon-reload'],check=True);after=status();assert before==after and all('ActiveState=active'in v for v in after.values());c=json.loads(Path('/home/dan/.local/share/BlinkDRS/pc-helper/config.json').read_text());assert c['prepared_identity_scoring']is True and c['validation_frame_cache_mb']==128 and c.get('validation_cache_audit_directory','')==''
result=dict(utc=time.time(),only_owned_observer_removed=True,production_services_unchanged=True,services=after,prepared_scoring=True,frame_cache_mb=128,audit_directory='',all_private_evidence_retained=True);(P/'morning-cleanup.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
PY
