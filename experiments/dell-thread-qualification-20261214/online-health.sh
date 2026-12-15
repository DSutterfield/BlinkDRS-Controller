set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time
out=dict(utc=time.time(),api={})
for ep in('health','clips?limit=20','liveview/status','liveview/recording'):
 start=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as response:value=json.load(response)
 out['api'][ep]=dict(seconds=time.monotonic()-start,**{k:value.get(k)for k in('status','active','state')if k in value})
out['available_kib']=int(next(line.split()[1]for line in Path('/proc/meminfo').read_text().splitlines()if line.startswith('MemAvailable:')))
out['temperature_c']=int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000
print(json.dumps(out))
PY
