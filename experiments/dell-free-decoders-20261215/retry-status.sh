set -eu
python3 - <<'PY'
from pathlib import Path
import json,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-free-decoders-20261215/qualification-cache-retry1');p=P/'qualification-status.json';out=json.loads(p.read_text())if p.exists()else dict(state='starting',results=[])
run=subprocess.run(['systemctl','show','blink-dell-free-decoders-recognition-20261215.service','-p','LoadState','-p','ActiveState','-p','SubState','-p','Result','-p','ExecMainStatus','-p','MemoryCurrent','-p','MemoryPeak','-p','CPUUsageNSec'],capture_output=True,text=True,timeout=5)
info=dict(line.split('=',1)for line in run.stdout.splitlines()if'='in line);out['private_unit']=info
if(P/'qualification-launched.json').exists()and out['state']not in('complete','stopped')and(info.get('ActiveState')in('failed','inactive')or info.get('LoadState')=='not-found'):
 out.update(state='stopped',error='Owned private qualification unit stopped before completion; inspect retained status and journal')
print(json.dumps(out))
PY
