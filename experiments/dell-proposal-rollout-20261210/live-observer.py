"""Observe bounded live RPC overlap; never cancel or replace production work."""
from pathlib import Path
from urllib.request import urlopen
import json,time,sqlite3,subprocess,traceback
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-proposal-rollout-20261210');R=Path('/home/dan/BlinkDRS-Controller');start=time.time();bad=0
def api(ep):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 return dict(seconds=time.monotonic()-t,status=v.get('status'),active=v.get('active'),state=v.get('state'))
def processes():
 out=[]
 for p in Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   argv=(p/'cmdline').read_bytes().split(b'\0')
   if not any(a.endswith(b'/pc_helper_bridge.py')or a==b'pc_helper_bridge.py'for a in argv[:4]):continue
   env=dict(s.split(b'=',1)for s in(p/'environ').read_bytes().split(b'\0')if b'='in s)
   group=(p/'cgroup').read_text().split('0::',1)[1].strip();cg=Path('/sys/fs/cgroup')/group.lstrip('/')
   limits={n:(cg/n).read_text().strip()for n in('memory.current','memory.peak','memory.events','memory.max','memory.swap.max','cpu.max')}
   kind='commit'if env.get(b'BLINK_ROUTE_SOURCE_IO_SECONDS')==b'120'else'claim'if limits['cpu.max']=='50000 100000'and limits['memory.max']=='536870912'else'other'
   out.append(dict(pid=int(p.name),kind=kind,threads={k.decode():env.get(k,b'').decode()for k in(b'BLINK_AI_THREADS',b'BLINK_AI_CV_THREADS',b'BLINK_PROPOSAL_THREADS')},limits=limits))
  except(OSError,ValueError):pass
 return out
def snapshot():
 with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
  db.row_factory=sqlite3.Row
  return dict(leases=[dict(r)for r in db.execute("SELECT token,catalog_id,status,accepted_at FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?",(start-1800,))],active=[dict(r)for r in db.execute("SELECT catalog_id,expires FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))],failed_jobs=[dict(r)for r in db.execute("SELECT catalog_id,state,message,updated_at FROM identity_analysis_jobs WHERE state='failed'AND updated_at>=datetime(?,'unixepoch')",(start-1800,))])
try:
 (P/'live-start.json').write_text(json.dumps(dict(utc=start,baseline=snapshot())))
 while time.time()-start<2400:
  row=dict(utc=time.time(),api={},processes=processes())
  for ep in('health','clips?limit=20','liveview/status','liveview/recording'):
   try:row['api'][ep]=api(ep)
   except BaseException as e:row['api'][ep]=dict(error=str(e),seconds=3)
  row['available_bytes']=int(next(l for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:')).split()[1])*1024
  slow=any(a['seconds']>1.5 or a.get('error')for a in row['api'].values());bad=bad+1 if slow else 0
  reasons=[]
  if bad>=3 or row['api']['health'].get('status')!='ok':reasons.append('controller health/latency')
  if row['available_bytes']<512*1048576:reasons.append('host memory reserve')
  if sum(p['kind']=='commit'for p in row['processes'])>1:reasons.append('multiple heavy validators')
  if sum(p['kind']=='claim'for p in row['processes'])>1:reasons.append('multiple bounded preparations')
  for p in row['processes']:
   if p['kind']=='commit'and(p['limits']['cpu.max']!='100000 100000'or p['limits']['memory.max']!='1610612736'or set(p['threads'].values())!={'1'}):reasons.append('validation limits')
   if p['limits']['memory.swap.max']!='0':reasons.append('swap limit')
  if reasons:(P/'live-safety-alert.json').write_text(json.dumps(dict(utc=time.time(),reasons=reasons,production_not_cancelled=True)))
  with(P/'live-samples.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
  if(P/'finish-live').exists():break
  time.sleep(4)
 (P/'live-finish.json').write_text(json.dumps(dict(utc=time.time(),final=snapshot(),safety_alert=(P/'live-safety-alert.json').exists())))
except BaseException as e:
 (P/'live-observer-error.json').write_text(json.dumps(dict(utc=time.time(),error=str(e),traceback=traceback.format_exc(),production_not_cancelled=True)));raise
