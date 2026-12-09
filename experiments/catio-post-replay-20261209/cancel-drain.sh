set -eu
python3 - <<'PY'
from pathlib import Path
import json,hashlib
h=Path('/home/dan/.local/share/BlinkDRS/pc-helper');r=Path('/home/dan/BlinkDRS-Controller');m=h/'claims-paused';c=json.loads((h/'config.json').read_text());assert c.get('prepared_identity_scoring',False)is False;assert all(hashlib.sha256((r/n).read_bytes()).hexdigest()==v for n,v in c['source_sha256'].items());assert m.read_text()=='BlinkDRS Catio scoring 20261209\n';m.unlink();print('Owned drain cancelled; coherent original runtime resumed')
PY
