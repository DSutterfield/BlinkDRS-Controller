set -eu
python3 - <<'PY'
from pathlib import Path
import sys,json
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-free-decoders-20261215/qualification-cache-retry1');sys.path.insert(0,str(P));from semantic_check import compare
out=[]
for cid in(44055,44053,44058):
 sides=[P/(str(cid)+'-'+m)for m in('baseline-before','candidate')]
 if not all((s/'published.json').exists()for s in sides):continue
 parts={name:compare(*[json.loads((s/name).read_text())for s in sides])for name in('replayed.json','prepared.json','published.json','capability-decisions.json')}
 out.append(dict(catalog_id=cid,decision_fields_exact=all(v['nonfloating_values_and_order_exact']for v in parts.values()),parts=parts))
print(json.dumps(out))
PY
