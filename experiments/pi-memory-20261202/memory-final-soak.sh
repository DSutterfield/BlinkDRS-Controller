python3 -B - <<'PY'
from pathlib import Path
import json,time,math,sqlite3,subprocess
from urllib.request import urlopen
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-memory-20261202');d=p/'paired-deploy';h=Path('/home/dan/.local/share/BlinkDRS/pc-helper')
result=json.loads((d/'deployed.json').read_text());assert result['passed']
marker=h/'claims-paused'
if marker.exists():
 assert marker.read_text()=='Pi memory fix staged cutover 2026-12-02\n';marker.unlink()
else:assert(p/'claims-pause-owned.json').exists(),'Cannot resume an unrelated cutover'
samples=[];errors=[];start=time.time();cfg=json.loads((h/'config.json').read_text());resumed=set()
def observe():
 with sqlite3.connect('file:'+cfg['db']+'?mode=ro',uri=True,timeout=3)as db:
  leases=db.execute("select owner,catalog_id,expires from pc_helper_leases where status='leased'and expires>?",(time.time(),)).fetchall()
 resumed.update(row[0]for row in leases if row[0]!='PI-fallback-slot-1')
 return leases
for _ in range(30):
 for endpoint in('health','clips?limit=10','liveview/status','liveview/recording'):
  t=time.perf_counter();error=None
  try:
   with urlopen('http://127.0.0.1:8000/api/v1/'+endpoint,timeout=3)as response:value=json.load(response)
   if endpoint=='health':assert value['status']=='ok'
  except Exception as exc:error=repr(exc);errors.append(error)
  samples.append(dict(endpoint=endpoint,seconds=time.perf_counter()-t,error=error))
 observe();time.sleep(1)
assert not errors,errors
values=sorted(v['seconds']for v in samples)
leases=observe();assert len(resumed)==3,leases
assert not any(row[0]=='PI-fallback-slot-1'for row in leases)
journal=subprocess.check_output(['journalctl','-u','blink-dvr.service','-u','blink-identity.service','-u','blink-pi-standby.service','--since','@'+str(int(result['utc'])),'--no-pager','-o','cat'],text=True)
result.update(postflight_http=dict(n=len(samples),errors=len(errors),p95_seconds=values[math.ceil(.95*len(values))-1],max_seconds=max(values)),pc_leases_resumed=leases,claims_pause_removed=True,postflight_database_busy_warnings=sum(any(term in line.lower()for term in('database is locked','database is busy','database busy','sqlite_busy'))for line in journal.splitlines()),services={u:subprocess.check_output(['systemctl','is-active',u],text=True).strip()for u in('blink-dvr.service','blink-identity.service','blink-pi-standby.service')})
assert all(v=='active'for v in result['services'].values())
result['pc_slot_owners_resumed']=sorted(resumed)
(d/'postflight-http.json').write_text(json.dumps(samples,indent=2));(d/'deployed.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
PY
