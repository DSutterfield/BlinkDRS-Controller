set -eu
python3 - <<'PY'
from pathlib import Path
import subprocess,json
units=['blink-exact-preparation-20261210','blink-exact-preparation-observer-20261210','blink-exact-preparation-guard-20261210','blink-exact-fastcache-20261210','blink-exact-fastcache-observer-20261210','blink-exact-fastcache-guard-20261210','blink-compact-reference-probe-20261210','blink-compact-reference-tests-20261210','blink-reference-rollout-drain-20261210']
out={}
for u in units:
 subprocess.run(['sudo','-n','systemctl','stop',u],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 state=subprocess.check_output(['systemctl','show',u,'-p','ActiveState','--value'],text=True).strip();assert state not in('active','activating','deactivating'),(u,state);out[u]=state
 subprocess.run(['sudo','-n','systemctl','reset-failed',u],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');assert not Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused').exists();(p/'diagnostics-cleanup.json').write_text(json.dumps(dict(passed=True,units=out),indent=2));print('All completed private diagnostic units stopped; normal claims remain enabled')
PY
