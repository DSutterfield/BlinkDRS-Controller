from pathlib import Path
import ast
P=Path(__file__).resolve().parent;s=(P.parent/'pi-compact-references-20261210/live_observer.py').read_text().replace('pi-compact-references-20261210','dell-shadow-verifier-20261210')
s=s.replace('disable only own feature on repeated health failure','request only private shadow stop on repeated health failure')
s=s.replace("while time.time()<cfg['end_utc']:","while time.time()<cfg['end_utc']and not(P/'shadow-finished.json').exists():")
begin=s.index("  current=json.loads((H/'config.json').read_text())")
end=s.index('\n with(P/\'live-samples.jsonl\')',begin)
s=s[:begin]+"  (P/'shadow-stop-request.json').write_text(json.dumps(dict(utc=time.time(),reason='Repeated controller response failure; stop only private Dell shadow')));break\n"+s[end:]
s=s.replace("(P/'live-guard-stop.json').exists()","(P/'shadow-stop-request.json').exists()")
ast.parse(s);(P/'loaded_observer.py').write_text(s)
(P/'start-loaded-observer.sh').write_text('''set -eu
python3 - <<'PY'
from pathlib import Path
import json,time,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210')
assert not Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused').exists()
assert json.loads((P/'pi-result.json').read_text())['passed']and json.loads((P/'pi-observer-result.json').read_text())['passed']
start=time.time();cfg=dict(start_utc=start,end_utc=start+5400,pi_threads=1,dell_workers=3,observe_only=True)
(P/'live-config.json').write_text(json.dumps(cfg,indent=2))
subprocess.run(['sudo','-n','systemd-run','--quiet','--unit=blink-shadow-loaded-observer-20261210','--uid=dan','-p','CPUQuota=20%','-p','MemoryMax=128M','-p','MemorySwapMax=0','-p','Nice=19','-p','RuntimeMaxSec=92min','/usr/bin/python3','-B',str(P/'loaded_observer.py')],check=True)
print(json.dumps(cfg))
PY
''',newline='\n')
(P/'loaded-state.sh').write_text("set -eu\npython3 - <<'PY'\nfrom pathlib import Path\nimport json\nP=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210')\nprint(json.dumps(dict(stop_requested=(P/'shadow-stop-request.json').exists(),progress=json.loads((P/'live-progress.json').read_text())if(P/'live-progress.json').exists()else None)))\nPY\n",newline='\n')
(P/'finish-observer.sh').write_text("set -eu\npython3 - <<'PY'\nfrom pathlib import Path\nimport json,time\nP=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');(P/'shadow-finished.json').write_text(json.dumps(dict(utc=time.time())))\nprint('Read-only loaded observer completion requested; production untouched')\nPY\n",newline='\n')
print('Built read-only Pi observation for loaded Dell phase; its guard stops only private shadow')
