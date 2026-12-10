"""Read-only client responsiveness samples during private proposal comparison."""
from pathlib import Path
from urllib.request import urlopen
import json,time
from json_atomic import read_helper_status
P=Path(__file__).resolve().parent;ROOT=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\proposal-20261210-attempt1');D=ROOT.parent.parent/'DellAnalyzer';started=time.time()
while time.time()-started<2400:
 s,e=read_helper_status(ROOT/'status.json',retry_seconds=.5)
 row=dict(utc=time.time(),proposal_threads=s.get('proposal_threads')if s else None,private_state=s.get('state')if s else None,observations={})
 t=time.monotonic()
 try:
  (D/'server-status.json').read_bytes();row['observations']['dell_status_read']=dict(seconds=time.monotonic()-t,error=None)
 except OSError as exc:row['observations']['dell_status_read']=dict(seconds=time.monotonic()-t,error=type(exc).__name__)
 for ep in('health','clips?limit=20'):
  t=time.monotonic()
  try:
   with urlopen('http://192.168.0.124:8000/api/v1/'+ep,timeout=3)as r:r.read()
   row['observations'][ep]=dict(seconds=time.monotonic()-t,error=None)
  except Exception as exc:row['observations'][ep]=dict(seconds=time.monotonic()-t,error=type(exc).__name__)
 with(P/'client-samples.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
 if s and s['state']in('complete','stopped'):break
 time.sleep(10)
(P/'client-observer-complete.json').write_text(json.dumps(dict(utc=time.time(),production_not_modified=True)))
