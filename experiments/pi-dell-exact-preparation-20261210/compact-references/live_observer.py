"""Bounded live verification, no claims or publications; disable only own feature on repeated health failure."""
from pathlib import Path
from urllib.request import urlopen
from contextlib import closing
import time,json,sqlite3,os,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');cfg=json.loads((P/'live-config.json').read_text());bad=0;seen=set()
def readgroup(g):
 out={}
 for n in('memory.current','memory.peak','memory.events','memory.max','memory.swap.max','cpu.max'):
  try:out[n]=(g/n).read_text().strip()
  except OSError:pass
 return out
while time.time()<cfg['end_utc']:
 row=dict(utc=time.time(),api={},processes=[])
 for ep in('health','liveview/status','liveview/recording','clips?limit=20'):
  t=time.monotonic()
  try:
   with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
   row['api'][ep]=dict(seconds=time.monotonic()-t,ok=True,**{k:v[k]for k in('status','active','state')if k in v})
  except Exception as e:row['api'][ep]=dict(seconds=time.monotonic()-t,ok=False,error=type(e).__name__)
 good=row['api']['health'].get('status')=='ok'and all(v['ok']and v['seconds']<1.5 for v in row['api'].values());bad=0 if good else bad+1
 row['available_bytes']=int(next(l for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:')).split()[1])*1024
 for p in Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   argv=(p/'cmdline').read_bytes().split(b'\0');script=next((a for a in argv[:4]if a.endswith(b'pc_helper_bridge.py')),None)
   if not script:continue
   env={k:v for item in(p/'environ').read_bytes().split(b'\0')if b'='in item for k,v in[item.decode(errors='replace').split('=',1)]if k in('BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS','BLINK_BOUNDED_TYPE_EXPORT')}
   cg=Path('/sys/fs/cgroup')/(p/'cgroup').read_text().split('0::',1)[1].strip().lstrip('/');rss=int(next(l for l in(p/'status').read_text().splitlines()if l.startswith('VmRSS:')).split()[1])*1024
   row['processes'].append(dict(pid=int(p.name),environment=env,rss_bytes=rss,limits=readgroup(cg)))
  except(OSError,StopIteration,IndexError):pass
 with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2))as c:
  row['accepted']=[r[0]for r in c.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?",(cfg['start_utc'],))]
  row['active']=[dict(catalog_id=r[0],owner=r[1])for r in c.execute("SELECT catalog_id,owner FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
 for f in(H/'outgoing').glob('*/manifest.json'):
  try:
   m=json.loads(f.read_text());cid=m['catalog_id']
   if cid in seen:continue
   if f.stat().st_mtime<cfg['start_utc']:continue
   seen.add(cid)
   with(P/'live-transfers.jsonl').open('a')as out:out.write(json.dumps(dict(catalog_id=cid,references_bytes=m['references_bytes'],reference_guard_rows=len(m.get('reference_guard',{}).get('rows',[])),utc=time.time()))+'\n')
  except(OSError,ValueError,KeyError):pass
 if bad>=3:
  current=json.loads((H/'config.json').read_text());current['bounded_reference_export']=False;stage=H/'config.reference-guard.json';stage.write_text(json.dumps(current,indent=2));os.chmod(stage,0o600);stage.replace(H/'config.json');(P/'live-guard-stop.json').write_text(json.dumps(dict(utc=time.time(),reason='Repeated controller response failure',feature_disabled=True)));break
 with(P/'live-samples.jsonl').open('a')as out:out.write(json.dumps(row)+'\n')
 (P/'live-progress.json').write_text(json.dumps(dict(utc=time.time(),accepted=row['accepted'],active=row['active'],bad=bad,api=row['api'])))
 time.sleep(min(10,max(.1,cfg['end_utc']-time.time())))
(P/'live-complete.json').write_text(json.dumps(dict(utc=time.time(),guard_stopped=(P/'live-guard-stop.json').exists())))
