set -eu
sudo -n python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time,sqlite3,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');assert M.read_text()=='Dell thread qualification20261214\n';t=P/'guard-lease.partial';t.write_text(json.dumps(dict(expires_utc=time.time()+180,purpose='Dell thread qualification20261214')));os.replace(t,P/'guard-lease.json')
with __import__('contextlib').closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3))as db:active=[r[0]for r in db.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
R=Path('/var/lib/blinkdrs-verifier');g=json.loads((R/'gateway.json').read_text());private=[]
for f in(R/'inputs/jobs').glob('*.json'):
 try:
  j=json.loads(f.read_text());sf=R/'state'/(j['job_id']+'.json')
  if j['binding'].get('pilot_id')==g['pilot_id']and sf.exists()and json.loads(sf.read_text()).get('state')=='leased':private.append(j['binding']['catalog_id'])
 except FileNotFoundError:pass
guard=json.loads((R/'continuous-health.json').read_text());out=dict(active=active,private_active=private,guard_ready=guard['ready']and time.time()<guard['valid_until'],utc=time.time())
samples=[]
for ep in ['health','clips?limit=20','liveview/status','liveview/recording']:
 started=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 elapsed=time.monotonic()-started
 out[ep]=dict(seconds=elapsed,**{k:v.get(k)for k in(['status']if ep=='health'else['active','state'])})
 samples.append(dict(utc=time.time(),endpoint=ep,seconds=elapsed,ok=True))
memory={line.split(':')[0]:int(line.split()[1])for line in Path('/proc/meminfo').read_text().splitlines()if line.startswith(('MemAvailable:','MemTotal:'))}
temp=int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000
out['pi_resources']=dict(available_kib=memory['MemAvailable'],temperature_c=temp)
old=P/'response-guard.json'
try:bad=json.loads(old.read_text())['slow_checks']
except(FileNotFoundError,ValueError,KeyError):bad=0
bad=bad+1 if any(row['seconds']>1.5 for row in samples)else 0
old.write_text(json.dumps(dict(slow_checks=bad)))
with(P/'controller.jsonl').open('a')as f:
 for row in samples:f.write(json.dumps(row)+'\n')
with(P/'pi-resources.jsonl').open('a')as f:f.write(json.dumps(dict(utc=time.time(),**out['pi_resources']))+'\n')
assert bad<3,'Private Pi responsiveness guard'
assert memory['MemAvailable']>=512*1024,'Private Pi512MiB available-memory guard'
assert temp<78,'Private Pi temperature guard'
print(json.dumps(out))
PY
