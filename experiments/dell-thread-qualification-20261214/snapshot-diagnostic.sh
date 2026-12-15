set -eu
sudo -n python3 - <<'PY'
from pathlib import Path
import json,subprocess,sqlite3
unit='blink-dell-thread-snapshot-20261214.service'
values=subprocess.check_output(['systemctl','show',unit,'-p','ControlGroup','-p','MemoryCurrent','-p','MemoryMax','-p','CPUUsageNSec','-p','ActiveState','-p','SubState'],text=True)
out=dict(properties=dict(line.split('=',1)for line in values.splitlines()if'='in line))
cg=Path('/sys/fs/cgroup')/out['properties']['ControlGroup'].lstrip('/')
out['cgroup']={name:(cg/name).read_text()for name in('memory.events','memory.pressure','io.stat','cpu.stat')if(cg/name).is_file()}
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True)as db:out['pages']=dict(total=db.execute('PRAGMA page_count').fetchone()[0],free=db.execute('PRAGMA freelist_count').fetchone()[0])
print(json.dumps(out))
PY
