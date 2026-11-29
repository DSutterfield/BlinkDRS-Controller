set -eu
export XDG_RUNTIME_DIR=/run/user/$(id -u)
python3 -B - <<'PY'
from pathlib import Path
import os,signal,time,subprocess,json
P=Path('/home/dan/BlinkDVR/.deployment-checks/packaged-renderer-20261129');units=['blink-offline-packaged-renderer-api'+s+'.service'for s in ('','2','3','4')];out={}
for u in units:
 v=subprocess.run(['systemctl','--user','show',u,'-p','MainPID','--value'],capture_output=True,text=True);pid=int(v.stdout.strip()or'0')
 if pid:
  args=Path('/proc')/str(pid)/'cmdline';assert any(str(P/'api.py').encode()in a for a in args.read_bytes().split(b'\0')),(u,pid,'Not private API')
  subprocess.run(['systemctl','--user','kill','--signal=SIGTERM',u],check=True)
  for _ in range(20):
   if not args.exists():break
   time.sleep(.25)
  if args.exists():
   assert any(str(P/'api.py').encode()in a for a in args.read_bytes().split(b'\0'));subprocess.run(['systemctl','--user','kill','--signal=SIGKILL',u],check=True)
  subprocess.run(['systemctl','--user','stop','--no-block',u],check=False)
 out[u]=int(subprocess.check_output(['systemctl','--user','show',u,'-p','MainPID','--value'],text=True).strip()or'0')
assert not any(out.values());(P/'evidence/cleanup.json').write_text(json.dumps(dict(passed=True,private_api_pids=out,live_units_untouched=True),indent=2));print(json.dumps(out))
PY

