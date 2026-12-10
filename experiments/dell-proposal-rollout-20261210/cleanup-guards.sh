set -eu
test ! -e /home/dan/.local/share/BlinkDRS/pc-helper/claims-paused
for unit in blink-dell-prepi-guard-20261210 blink-pi-doorway-guard-20261210 blink-dell-proposals-guard-20261210 blink-dell-proposal-rollout-guard-20261210; do
 sudo -n systemctl disable --now "$unit.service"
done
python3 - <<'PY'
from pathlib import Path
import json,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-proposal-rollout-20261210');(P/'temporary-guards-disabled.json').write_text(json.dumps(dict(utc=time.time(),claims_paused=False,temporary_guards_disabled=True,production_services_not_stopped=True)))
print('Temporary owned pause guards disabled after completed tests; live analysis continues')
PY
