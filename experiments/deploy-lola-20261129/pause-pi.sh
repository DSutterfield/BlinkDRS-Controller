set -eu
python3 -B - <<'PY'
from pathlib import Path
import json,subprocess
from urllib.request import urlopen
P=Path('/home/dan/BlinkDRS-offline/deploy-lola-20261129').resolve();H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');marker=H/'claims-paused';assert json.loads((P/'evidence/rollback-verified.json').read_text())['passed'];assert not marker.exists()
get=lambda n:json.load(urlopen('http://127.0.0.1:8000/api/v1/'+n,timeout=15));assert not get('liveview/status')['active']and get('liveview/recording')['state']in('idle','saved')
s=json.loads((H/'pi-fallback/supervisor-status.json').read_text());assert s['state']=='standby'and not s.get('model_process_started')
marker.write_text('Controlled C129/H57 deployment; current jobs may finish\n');subprocess.run(['sudo','-n','systemctl','stop','blink-pi-standby.service'],check=True,timeout=35);print('Paused new claims; idle Pi standby stopped; existing PC analysis may finish')
PY
