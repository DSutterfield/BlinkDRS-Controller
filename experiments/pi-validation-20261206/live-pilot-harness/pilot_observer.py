"""Read-only live pilot observer1.0.1,2026-12-06; owns only its analysis pause."""
from pathlib import Path
import json,time,sqlite3,subprocess,traceback,math
from urllib.request import urlopen
from pilot_control import P,H,SRC,read,save,pause,release,active,verify
start=time.time();save('observer-start.json',{'utc':start});bad=0;lastverify=0;seen={};phases={};fail=None
try:
 while True:
  now=time.time();c=read('control.json');state=c['state'];phase=c.get('phase','setup')
  if state in('recovered','emergency_recovered'):break
  row=dict(utc=now,state=state,phase=phase,available_mib=int(next(l.split()[1]for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:')))/1024,temperature_c=int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000)
  if now-lastverify>60:verify();lastverify=now
  if row['available_mib']<512:fail='System reserve below512MiB'
  if row['temperature_c']>78:fail='Temperature above78C'
  if(P/'safety-alert.json').exists():fail=read('safety-alert.json')['error']
  if now>c['absolute_deadline_utc']:fail='Absolute bounded pilot deadline'
  with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
   db.row_factory=sqlite3.Row;row['active']=[dict(r)for r in db.execute("SELECT owner,catalog_id,token FROM pc_helper_leases WHERE status='leased'AND expires>?",(now,))]
   if len(row['active'])>3 or any(not r['owner'].startswith('DRS0003-slot-')for r in row['active']):fail='Unexpected analyzer owner or slot count'
   row['queued']=db.execute("SELECT count(*)FROM identity_analysis_jobs j JOIN clips c ON c.id=j.catalog_id WHERE j.state='queued'AND c.local_present=1").fetchone()[0]
   rows=[dict(r)for r in db.execute('SELECT rowid,token,catalog_id,owner,status,expires,accepted_at FROM pc_helper_leases WHERE rowid>?',(c['initial_rowid'],))]
   for r in rows:
    prior=seen.get(r['token']);r['phase']=prior['phase']if prior else phase;r['first_seen_utc']=prior['first_seen_utc']if prior else now
    if prior is None or prior['status']!=r['status']:
     with(P/'leases.jsonl').open('a')as f:f.write(json.dumps(dict(observed_utc=now,**r))+'\n')
    seen[r['token']]=r
  for endpoint in('health','clips?limit=10','liveview/status','liveview/recording'):
   t=time.perf_counter();error=None;value={}
   try:
    with urlopen('http://127.0.0.1:8000/api/v1/'+endpoint,timeout=3)as response:value=json.load(response)
   except Exception as exc:error=str(exc)
   elapsed=time.perf_counter()-t;bad=bad+1 if error or elapsed>2 else 0
   if bad>=3:fail='Three consecutive controller delays/errors'
   if endpoint=='liveview/status'and value.get('active'):fail='Live View takes priority'
   if endpoint=='liveview/recording'and value.get('state')not in(None,'idle','saved'):fail='Recording takes priority'
   with(P/'http.jsonl').open('a')as f:f.write(json.dumps(dict(utc=time.time(),phase=phase,state=state,endpoint=endpoint,seconds=elapsed,error=error))+'\n')
  with(P/'samples.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
  if state=='measuring'and(now>=c['deadline_utc']or fail):
   pause();c.update(state='draining',measurement_ended_utc=min(now,c['deadline_utc']),reason=fail or'Phase complete');save('control.json',c)
   with(P/'phase-events.jsonl').open('a')as f:f.write(json.dumps(c)+'\n')
  save('observer-status.json',dict(utc=time.time(),phase=phase,state=c['state'],reason=fail,active=row['active'],queued=row['queued'],leases=list(seen.values()),memory=row))
  time.sleep(5)
except BaseException:
 fail=traceback.format_exc();pause();save('observer-error.json',dict(utc=time.time(),error=fail));raise
finally:save('observer-ended.json',dict(utc=time.time(),error=fail))
