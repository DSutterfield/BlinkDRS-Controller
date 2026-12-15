set -eu
python3 - <<'PY'
from pathlib import Path
import json,time
p=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214').resolve();root=Path('/home/dan/BlinkDVR/.deployment-checks').resolve();assert p.is_relative_to(root)
assert not Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused').exists(),'Do not disturb another active drain'
archive=p/'snapshot-attempt1';archive.mkdir(mode=0o700)
for name in('catalog-frozen.sqlite','catalog-frozen.sqlite-journal','catalog-frozen.sqlite-wal','catalog-frozen.sqlite-shm','snapshot-status.json','snapshot.json','drain-started.json'):
 source=p/name;target=archive/name
 assert source.resolve().is_relative_to(p)and target.resolve().is_relative_to(archive)and not target.exists()
 if source.exists():source.rename(target)
(archive/'retention.json').write_text(json.dumps(dict(utc=time.time(),private_snapshot_setup_deadline=True,live_claims_resumed=True,all_partial_files_retained=True)))
print('Private incomplete copy and prior drain metadata retained; original catalog untouched')
PY
