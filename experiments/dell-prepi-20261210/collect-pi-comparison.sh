set -eu
python3 - <<'PY'
from pathlib import Path
import json,hashlib,zipfile
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-prepi-20261210')
names=['pi-cache64-attempt2-result.json','replay64-attempt2-observer.json','replay64-attempt2-samples.jsonl','pi-cache8-paired-result.json','replay8-paired-observer.json','replay8-paired-samples.jsonl']
for n in names:assert(P/n).is_file(),n
manifest={n:hashlib.sha256((P/n).read_bytes()).hexdigest()for n in names};(P/'pi-comparison-hashes.json').write_text(json.dumps(manifest,indent=2))
with zipfile.ZipFile(P/'pi-comparison.zip','w',zipfile.ZIP_DEFLATED)as z:
 for n in names+['pi-comparison-hashes.json']:z.write(P/n,n)
print(json.dumps(dict(sha256=hashlib.sha256((P/'pi-comparison.zip').read_bytes()).hexdigest(),files=len(names))))
PY
