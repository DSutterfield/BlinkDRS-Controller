set -eu
export XDG_RUNTIME_DIR=/run/user/1000
python3 -B - <<'PY'
from pathlib import Path
import subprocess,json,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/deploy-lola-20261129');u='blink-deployed-lola-20261129-review.service';cmd=subprocess.check_output(['systemctl','--user','show',u,'-p','ExecStart','--value'],text=True);assert str(P/'postreview/api.py')in cmd
assert json.loads((P/'postreview/evidence/packaged-confirmations.json').read_text())['passed']
subprocess.run(['systemctl','--user','stop',u],check=True)
assert subprocess.run(['systemctl','--user','is-active','--quiet',u]).returncode!=0
(P/'evidence/private-review-stopped.json').write_text(json.dumps(dict(passed=True,utc=time.time(),unit=u,live_services_unchanged=True),indent=2));print('Private review API stopped; live services unchanged')
PY
