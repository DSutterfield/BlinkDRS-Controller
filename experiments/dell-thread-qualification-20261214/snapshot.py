"""Freeze only a private catalog copy; live database is opened read-only."""
from pathlib import Path
from contextlib import closing
import os,sys,json,time,sqlite3,hashlib,shutil
P=Path(__file__).resolve().parent;R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');sys.path.insert(0,str(R))
def save(name,value):
 f=P/name;t=f.with_suffix('.partial');t.write_text(json.dumps(value));os.replace(t,f)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for value in iter(lambda:f.read(1024**2),b''):h.update(value)
 return h.hexdigest()
try:
 marker=H/'claims-paused'
 if marker.exists():assert marker.read_text()=='Dell thread qualification20261214\n'
 cfg=json.loads((H/'config.json').read_text());cfg.update(json.loads((R/'.pi-standby-policy.json').read_text()))
 db=Path('/home/dan/BlinkDVR/blink_catalog.db');dest=P/'catalog-frozen.sqlite';assert not dest.exists()
 assert shutil.disk_usage(P).free>db.stat().st_size*9+20*1024**3
 save('snapshot-status.json',dict(state='copying',utc=time.time()))
 last=[0.]
 def progress(status,remaining,total):
  if time.monotonic()-last[0]>2:save('snapshot-status.json',dict(state='copying',utc=time.time(),remaining_pages=remaining,total_pages=total));last[0]=time.monotonic()
 with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=3))as source,closing(sqlite3.connect(dest))as target:
  # This is a new disposable private copy, never a production connection.
  # Validate and fsync once at completion instead of journaling a new copy.
  target.execute('PRAGMA journal_mode=OFF');target.execute('PRAGMA synchronous=OFF')
  source.execute('BEGIN');source.execute('SELECT count(*)FROM clips').fetchone();source.backup(target,pages=256,progress=progress,sleep=.05)
  save('snapshot-status.json',dict(state='checking',utc=time.time()))
  assert target.execute('PRAGMA quick_check').fetchone()[0]=='ok'
 with dest.open('rb')as stream:os.fsync(stream.fileno())
 from pc_helper_background import route_environment,review_pilot_environment
 flags=route_environment(cfg);flags.update(review_pilot_environment(cfg))
 source_files=list(R.glob('*.py'))+list((R/'tools/dell-verifier').glob('*.py'))+list((R/'ai-models').glob('*.json'))+list((R/'ai-models').glob('cat-reviewed*.jpg'))
 pins={str(f.relative_to(R)):sha(f)for f in source_files}
 save('snapshot.json',dict(schema=1,utc=time.time(),catalog_sha256=sha(dest),catalog_bytes=dest.stat().st_size,source_pins=pins,flags=flags,ffmpeg=cfg['source_ffmpeg'],ffmpeg_sha256=sha(Path(cfg['source_ffmpeg']))))
 dest.chmod(0o400);save('snapshot-status.json',dict(state='complete',utc=time.time()))
except BaseException as e:save('snapshot-status.json',dict(state='stopped',utc=time.time(),error=str(e)));raise
