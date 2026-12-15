set -eu
sudo -n python3 - <<'PY'
from pathlib import Path
import json,subprocess
unit='blink-dell-thread-snapshot-20261214.service'
group=subprocess.check_output(['systemctl','show',unit,'-p','ControlGroup','--value'],text=True).strip();assert group
cg=Path('/sys/fs/cgroup')/group.lstrip('/');stats=dict(line.split()for line in(cg/'memory.stat').read_text().splitlines())
available=int(next(line.split()[1]for line in Path('/proc/meminfo').read_text().splitlines()if line.startswith('MemAvailable:')))*1024
assert available>4*1024**3 and int(stats['anon'])<128*1024**2,'No safe file-cache-only allowance'
assert int(stats['file'])>768*1024**2,'File cache is not the constrained working set'
before={k:int(stats[k])for k in('anon','file')}
subprocess.run(['systemctl','set-property','--runtime',unit,'MemoryMax=3G'],check=True)
print(json.dumps(dict(private_copy_only=True,before=before,available_bytes=available,memory_max=3*1024**3,production_analysis_limits_changed=False)))
PY
