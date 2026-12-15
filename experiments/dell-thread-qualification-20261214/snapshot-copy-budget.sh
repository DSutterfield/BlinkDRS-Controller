set -eu
sudo -n python3 - <<'PY'
from pathlib import Path
import subprocess,json
available=int(next(line.split()[1]for line in Path('/proc/meminfo').read_text().splitlines()if line.startswith('MemAvailable:')))*1024
assert available>3*1024**3,'Insufficient reserve for private snapshot page cache'
unit='blink-dell-thread-snapshot-20261214.service'
subprocess.run(['systemctl','set-property','--runtime',unit,'MemoryMax=1G'],check=True)
print(json.dumps(dict(private_snapshot_only=True,available_bytes_before=available,memory_max_bytes=1024**3,production_settings_changed=False)))
PY
