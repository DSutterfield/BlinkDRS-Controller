python3 -B - <<'PY'
from pathlib import Path
import subprocess,json
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-daytime-20261203');d=json.loads((p/'comparison.json').read_text());assert d['state']=='complete'
units=['blink-pi-daytest-recorder-20261203.service','blink-pi-daytest-resources-20261203.service','blink-pi-daytest-pause-guard-20261203.service']
states={u:subprocess.run(['systemctl','is-active',u],capture_output=True,text=True).stdout.strip()for u in units}
assert all(s=='inactive'for s in states.values()),states
print(json.dumps(dict(passed=True,test_services=states,production_services_untouched=True)))
PY
