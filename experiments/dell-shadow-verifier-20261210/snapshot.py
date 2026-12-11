"""Shadow diagnostic1.1.0,2026-12-10: bounded read-only online catalog snapshot."""
from pathlib import Path
from urllib.request import urlopen
from contextlib import closing
import sqlite3,time,json,hashlib,sys
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');R=Path('/home/dan/BlinkDRS-Controller');started=time.time();last=0;P.mkdir(exist_ok=True);out=dict(passed=False,started_utc=started)
def probe(*args):
 global last
 if time.time()-started>420:raise TimeoutError('Private snapshot deadline')
 if time.time()-last<3:return
 last=time.time();row=dict(utc=last,api={})
 for ep in('health','liveview/status','liveview/recording','clips?limit=20'):
  t=time.monotonic()
  with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as response:v=json.load(response)
  row['api'][ep]=time.monotonic()-t
  if row['api'][ep]>1.5 or(ep=='health'and v.get('status')!='ok'):raise RuntimeError('Snapshot controller response guard')
  if(ep=='liveview/status'and v.get('active'))or(ep=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Live View/recording priority')
 with(P/'snapshot-samples.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
try:
 probe();cfg=json.loads(Path('/home/dan/.local/share/BlinkDRS/pc-helper/config.json').read_text());assert cfg['max_slots']==3 and cfg['bounded_reference_export']is True
 baseline=json.loads((P/'expected-pi-runtime.json').read_text());assert len(baseline['files'])==175
 for n,v in baseline['files'].items():assert hashlib.sha256((R/n).read_bytes()).hexdigest()==v['sha256'],n
 target=P/'scoring.sqlite';assert not target.exists()
 with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2))as source,closing(sqlite3.connect(target))as dest:
  source.execute('BEGIN');source.execute('SELECT schema_version FROM schema_info').fetchone();source.backup(dest,pages=128,progress=probe,sleep=.01)
 out.update(passed=True,bytes=target.stat().st_size,production_catalog_read_only=True,source_pins=175)
except BaseException as e:
 import traceback
 out.update(error=repr(e),traceback=traceback.format_exc())
finally:out['finished_utc']=time.time();(P/'snapshot-result.json').write_text(json.dumps(out,indent=2));print(json.dumps(out),flush=True)
