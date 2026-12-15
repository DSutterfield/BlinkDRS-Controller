set -eu
python3 - <<'PY'
from pathlib import Path
import json,subprocess,time
unit='blink-dell-free-decoders-recognition-20261215.service';pid=int(subprocess.check_output(['systemctl','show',unit,'-p','ExecMainPID','--value'],text=True).strip());out=dict(utc=time.time(),pid=pid)
if pid:
 p=Path('/proc')/str(pid);out['wait_channel']=(p/'wchan').read_text().strip();out['io']={k.strip():int(v)for k,v in(line.split(':',1)for line in(p/'io').read_text().splitlines())};out['catalog_handles']=[]
 for f in(p/'fd').iterdir():
  try:s=str(f.readlink())
  except OSError:continue
  if s.endswith(('.db','.sqlite')):out['catalog_handles'].append(s)
 case=Path('/home/dan/BlinkDVR/.deployment-checks/dell-free-decoders-20261215/44055-baseline-before');files=[f for f in case.rglob('*')if f.is_file()];out['case_files']=len(files);out['case_file_bytes']=sum(f.stat().st_size for f in files)
print(json.dumps(out))
PY
