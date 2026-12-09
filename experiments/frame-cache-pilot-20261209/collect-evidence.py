"""Collect whitelisted diagnostics only; excludes videos, packets and references."""
from pathlib import Path
import json,zipfile,hashlib,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/frame-cache-pilot-20261209');paths=[]
for n in ['qualification-status.json','qualification-completion.json','qualification-candidate-hashes.json','pi-unit-result.json','pi-tests.txt','pi-deploy-result.json','postflight.json','qualification-transition.json','qualification-samples.jsonl']:
 if(P/n).exists():paths.append(P/n)
for label in ['control','pilot']:
 D=P/label
 if not D.exists():continue
 paths.extend(f for f in D.iterdir()if f.is_file()and f.suffix in('.json','.jsonl'))
 if(D/'cache-audit').exists():paths.extend((D/'cache-audit').glob('*.json'))
paths.extend((P/'runs').glob('*/result.json'))
manifest={str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest()for f in paths};(P/'evidence-manifest.json').write_text(json.dumps(dict(utc=time.time(),files=manifest),indent=2))
with zipfile.ZipFile(P/'evidence.zip','w',zipfile.ZIP_DEFLATED)as z:
 for f in paths+[P/'evidence-manifest.json']:z.write(f,str(f.relative_to(P)))
print(json.dumps(dict(files=len(paths),bytes=(P/'evidence.zip').stat().st_size)))
