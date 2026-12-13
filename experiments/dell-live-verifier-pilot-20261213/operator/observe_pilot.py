"""Bounded live-pilot observer1.0.1. Read-only catalog/API sampling."""
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import time,json,sqlite3,os,subprocess,re
P=Path(__file__).resolve().parent;cfg=json.loads((P/'pilot-config-private.json').read_text());H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');db='file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro';start=cfg['started'];until=cfg['until'];live=P/'live';done=set();stop_reason='timebox'
while time.time()<until:
 sample=dict(utc=time.time(),api={},heavy=[])
 for ep in('health','liveview/status','liveview/recording','clips?limit=20'):
  t=time.monotonic()
  try:
   with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as f:v=json.load(f)
   sample['api'][ep]=dict(seconds=time.monotonic()-t,ok=True,**{k:v[k]for k in('active','state','status')if k in v})
  except Exception as e:sample['api'][ep]=dict(seconds=time.monotonic()-t,ok=False,error_kind=type(e).__name__)
 sample['available_bytes']=int(next(l for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:')).split()[1])*1024
 for proc in Path('/proc').glob('[0-9]*'):
  try:
   argv=(proc/'cmdline').read_bytes().split(b'\0')
   if not any(x.endswith(b'pc_helper_bridge.py')for x in argv[:4]):continue
   env=dict(x.split('=',1)for x in(proc/'environ').read_text().split('\0')if'='in x);cg=Path('/sys/fs/cgroup')/(proc/'cgroup').read_text().split('0::')[1].strip().lstrip('/')
   sample['heavy'].append(dict(pid=int(proc.name),threads={k:env.get(k)for k in('BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS')},limits={n:(cg/n).read_text().strip()for n in('cpu.max','memory.max','memory.swap.max','memory.peak','memory.events')}))
  except(OSError,IndexError):pass
 with closing(sqlite3.connect(db,uri=True,timeout=2))as c:
  sample['accepted']=c.execute("select count(*) from pc_helper_leases where status='accepted'and accepted_at>=?",(start,)).fetchone()[0]
  sample['new_failures']=c.execute("select count(*) from identity_analysis_jobs where state='failed'and updated_at>=datetime(?,'unixepoch')",(start,)).fetchone()[0]
  for f in live.glob('*/job.json'):
   job=json.loads(f.read_text());cid=job['binding']['catalog_id']
   if c.execute("select 1 from pc_helper_leases where catalog_id=?and status='accepted'and result_sha256=?",(cid,job['binding']['packet_sha256'])).fetchone():done.add(cid)
 sample['pilot_accepted']=sorted(done)
 with(P/'samples-private.jsonl').open('a')as f:f.write(json.dumps(sample)+'\n')
 reason=None
 if(live/'quality-stop.json').exists():reason='recognition_comparison_disagreement'
 if any(set(p['threads'].values())!={'1'}for p in sample['heavy']):reason='thread_guard'
 if sample['available_bytes']<1024**3:reason='memory_reserve_guard'
 if any('oom_kill 0'not in p['limits']['memory.events']for p in sample['heavy']):reason='memory_limit_event'
 if sample['new_failures']:reason='new_analysis_failure'
 if len(done)>=cfg['maximum_clips']:reason='bounded_clip_sample_complete'
 if reason:stop_reason=reason;break
 time.sleep(10)
# Revoke only this pilot; never touch another operator's config/pause marker.
current=json.loads((H/'config.json').read_text());active=current.get('dell_verifier_pilot')
if active and active['pilot_id']==cfg['pilot_id']:
 current['dell_verifier_pilot']=None;t=H/'config.pilot-finish.json';t.write_text(json.dumps(current,indent=2));os.chmod(t,0o600);os.replace(t,H/'config.json')
(P/'pilot-complete.json').write_text(json.dumps(dict(started=start,finished=time.time(),stop_reason=stop_reason,pilot_accepted=sorted(done),pi_final_acceptance=True,pi_threads=1,dell_workers=3),indent=2))
print('Pilot complete: '+stop_reason,flush=True)
