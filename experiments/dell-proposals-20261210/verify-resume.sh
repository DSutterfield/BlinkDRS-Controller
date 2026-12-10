set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json
h=Path('/home/dan/.local/share/BlinkDRS/pc-helper');c=json.loads((h/'config.json').read_text());assert not(h/'claims-paused').exists();assert c['prepared_identity_scoring']is True and c['validation_frame_cache_mb']==128 and c['max_slots']==3
with urlopen('http://127.0.0.1:8000/api/v1/health',timeout=3)as r:v=json.load(r)
assert v['status']=='ok';print('Live claims resumed, Pi healthy; production configuration unchanged')
PY
