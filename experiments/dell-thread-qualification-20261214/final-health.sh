set -eu
sudo -n python3 - <<'PY'
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import json,time,sqlite3,subprocess,hashlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/var/lib/blinkdrs-verifier');repo=Path('/home/dan/BlinkDRS-Controller');code=Path('/opt/blinkdrs-verifier-v1');c=json.loads((H/'config.json').read_text());g=json.loads((R/'gateway.json').read_text());v=json.loads((R/'continuous-health.json').read_text());sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert not(H/'claims-paused').exists()and c['max_slots']==3 and c['dell_verifier_pilot']['mode']=='continuous'and g['continuous_enabled']and v['ready']and time.time()<v['valid_until']
assert all(sha(repo/n)==h for n,h in c['source_sha256'].items())and all(sha(repo/'tools/dell-verifier'/n)==h for n,h in c['verifier_app_sha256'].items())and all(sha(code/n)==h for n,h in g['code_sha256'].items())
start=min(json.loads((P/'drain-started.json').read_text())['utc'],json.loads((P/'snapshot-attempt1/drain-started.json').read_text())['utc']);end=time.time();out=dict(utc=end,start=start,claims_resumed=True,continuous_enabled=True,source_pins_exact=True,threads_changed=False,api={})
for ep in('health','about','clips?limit=20','liveview/status','liveview/recording'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as f:a=json.load(f)
 out['api'][ep]=dict(seconds=time.monotonic()-t,**{k:a[k]for k in('status','version','active','state')if k in a})
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True))as db:
 out['drained_accepted']=db.execute('select catalog_id,status from pc_helper_leases where catalog_id in(44157,44158,44159,44160,44161,44162,44163,44164,44165,44166,44167,44168)').fetchall();out['live_active']=db.execute("select catalog_id from pc_helper_leases where status='leased'and expires>?",(end,)).fetchall();out['failed_jobs']=db.execute("select catalog_id from identity_analysis_jobs where state='failed'and cast(strftime('%s',updated_at)as integer)between ?and ?",(start,end)).fetchall()
logs=subprocess.check_output(['journalctl','-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby','--since=@'+str(int(start)),'--until=@'+str(int(end)),'--no-pager','-o','cat'],text=True);kernel=subprocess.check_output(['journalctl','-k','--since=@'+str(int(start)),'--until=@'+str(int(end)),'--no-pager','-o','cat'],text=True);out['database_busy_lines']=sum(any(s in l.lower()for s in('database is locked','database is busy','sqlite_busy'))for l in logs.splitlines());out['kernel_oom_kill_events']=sum('Killed process'in l for l in kernel.splitlines())
(P/'final-health.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
sudo -n systemctl disable --now blink-dell-thread-qualification-guard-20261214.service
