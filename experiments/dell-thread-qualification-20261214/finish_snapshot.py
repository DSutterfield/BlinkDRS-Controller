"""Seal an API-completed online backup; do not recopy or mutate its records."""
from pathlib import Path
from contextlib import closing
import os,sys,json,sqlite3,hashlib
P=Path(__file__).resolve().parent;R=Path('/home/dan/BlinkDRS-Controller');sys.path.insert(0,str(R))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as stream:
  for block in iter(lambda:stream.read(1024**2),b''):h.update(block)
 return h.hexdigest()
def save(name,data):
 path=P/name;temp=path.with_suffix('.partial');temp.write_text(json.dumps(data));os.replace(temp,path)
try:
 old=json.loads((P/'snapshot-status.json').read_text());assert old['state']in('checking','sealing'),'Require evidence that sqlite backup() returned successfully'
 copy=P/'catalog-frozen.sqlite';assert copy.resolve().is_relative_to(P.resolve())
 import time
 origin=old.get('backup_complete_at',old['utc'])
 def phase(step):save('snapshot-status.json',dict(state='sealing',step=step,utc=time.time(),backup_complete_at=origin))
 phase('schema-and-counts')
 schema="SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY type,name"
 with closing(sqlite3.connect(copy.as_uri()+'?mode=ro',uri=True))as frozen,closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3))as live:
  assert frozen.execute(schema).fetchall()==live.execute(schema).fetchall(),'Schema changed; retain copy but do not qualify'
  pages=frozen.execute('PRAGMA page_count').fetchone()[0];size=frozen.execute('PRAGMA page_size').fetchone()[0]
  assert pages*size==copy.stat().st_size
  counts={name:frozen.execute('SELECT count(*)FROM '+name).fetchone()[0]for name in('clips','identities','identity_samples','clip_detections','identity_evidence','subject_type_samples')}
 phase('durability')
 with copy.open('rb')as stream:os.fsync(stream.fileno())
 phase('source-pins')
 cfg=json.loads(Path('/home/dan/.local/share/BlinkDRS/pc-helper/config.json').read_text());cfg.update(json.loads((R/'.pi-standby-policy.json').read_text()))
 from pc_helper_background import route_environment,review_pilot_environment
 flags=route_environment(cfg);flags.update(review_pilot_environment(cfg))
 files=list(R.glob('*.py'))+list((R/'tools/dell-verifier').glob('*.py'))+list((R/'ai-models').glob('*.json'))+list((R/'ai-models').glob('cat-reviewed*.jpg'))
 pins={str(f.relative_to(R)):sha(f)for f in files}
 phase('file-hash')
 save('snapshot.json',dict(schema=1,utc=time.time(),catalog_sha256=sha(copy),catalog_bytes=copy.stat().st_size,source_pins=pins,flags=flags,ffmpeg=cfg['source_ffmpeg'],ffmpeg_sha256=sha(Path(cfg['source_ffmpeg'])),copy_validation=dict(sqlite_backup_api_completed=True,backup_complete_at=origin,schema_matches_live=True,pages_match_size=True,table_counts=counts,full_quick_check_completed=False,reason='Whole-history scan not required for this bounded private functional qualification; scoped replay/scoring/publication tests still required.')))
 copy.chmod(0o400);save('snapshot-status.json',dict(state='complete',utc=time.time(),full_quick_check_completed=False))
except BaseException as error:save('snapshot-status.json',dict(state='stopped',error=str(error)));raise
