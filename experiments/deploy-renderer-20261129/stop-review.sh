set -eu
export XDG_RUNTIME_DIR=/run/user/$(id -u)
python3 -B - <<'PY'
from pathlib import Path
import json,subprocess,time
P=Path('/home/dan/BlinkDRS-offline/deploy-renderer-20261129').resolve();T=P/'postreview';assert json.loads((T/'evidence/packaged-confirmations.json').read_text())['passed'];u='blink-deployed-renderer-20261129-review.service';args=subprocess.check_output(['systemctl','--user','show',u,'-p','ExecStart','--value'],text=True);assert str(T/'api.py')in args or '/home/dan/BlinkDRS-offline/deploy-renderer-20261129/postreview/api.py'in args
subprocess.run(['systemctl','--user','stop','--no-block',u],check=True)
for _ in range(20):
 if subprocess.check_output(['systemctl','--user','show',u,'-p','MainPID','--value'],text=True).strip()=='0':break
 time.sleep(.25)
else:subprocess.run(['systemctl','--user','kill','--signal=SIGKILL',u],check=True)
assert subprocess.check_output(['systemctl','--user','show',u,'-p','MainPID','--value'],text=True).strip()=='0'
(P/'evidence/private-review-stopped.json').write_text(json.dumps(dict(passed=True,unit=u)));print('Stopped private review API; production unchanged')
PY
