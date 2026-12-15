set -eu
python3 - <<'PY'
from pathlib import Path
import subprocess,json,time
unit='blink-dell-free-decoders-recognition-20261215.service';group=subprocess.run(['systemctl','show',unit,'-p','ControlGroup','--value'],capture_output=True,text=True,timeout=5).stdout.strip();out=dict(utc=time.time(),unit=unit,control_group=group)
if group:
 root=Path('/sys/fs/cgroup')/group.lstrip('/')
 for name in('memory.stat','memory.events'):
  path=root/name
  if path.exists():out[name]={k:int(v)for k,v in(line.split()for line in path.read_text().splitlines())if k in('anon','file','file_dirty','file_writeback','kernel','max','oom','oom_kill','high')}
print(json.dumps(out))
PY
