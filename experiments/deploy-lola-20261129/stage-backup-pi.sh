set -eu
python3 -B - <<'PY'
from pathlib import Path
from contextlib import closing
import json,hashlib,zipfile,sqlite3,shutil,time,os
P=Path('/home/dan/BlinkDRS-offline/deploy-lola-20261129').resolve();R=Path('/home/dan/BlinkDRS-Controller');B=P/'backup-pi';sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();os.nice(10)
with zipfile.ZipFile(P/'release.zip')as z:
 assert all((P/n).resolve().is_relative_to(P)for n in z.namelist());z.extractall(P)
m=json.loads((P/'source-manifest.json').read_text());assert len(m)==170
old={}
for n,h in m.items():
 f=P/'controller'/n;assert sha(f)==h
 if n.endswith('.py'):compile(f.read_bytes(),n,'exec')
 dst=R/n;old[n]=sha(dst)if dst.exists()else None
 if dst.exists():
  target=B/'source'/n;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dst,target);assert sha(target)==old[n]
(B/'files.json').write_text(json.dumps(old,indent=2))
source=Path('/home/dan/BlinkDVR/blink_catalog.db');assert shutil.disk_usage(source.parent).free>source.stat().st_size*2,'Insufficient rollback snapshot headroom';dest=B/'catalog.sqlite';assert not dest.exists()
with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True,timeout=30))as a,closing(sqlite3.connect(dest))as b:
 a.execute('BEGIN');a.execute('SELECT count(*)FROM sqlite_master').fetchone();a.backup(b,pages=4096,sleep=.05);a.rollback()
with closing(sqlite3.connect(dest))as c:assert c.execute('PRAGMA quick_check').fetchone()[0]=='ok'
out=dict(passed=True,source_pins=170,source_files_backed_up=sum(h is not None for h in old.values()),catalog_backup=str(dest),catalog_bytes=dest.stat().st_size,catalog_sha256=sha(dest),sqlite_quick_check='ok',do_not_restore_over_later_reviews=True,utc=time.time())
(P/'evidence/rollback-verified.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
