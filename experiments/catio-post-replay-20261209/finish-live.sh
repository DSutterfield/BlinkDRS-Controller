set -eu
python3 - <<'PY'
from pathlib import Path
from urllib.request import urlopen
import json,time,sqlite3,hashlib,os,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');D=P/'live';H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller');c=json.loads((H/'config.json').read_text());guard=json.loads((D/'guard-result.json').read_text());window=json.loads((D/'config.json').read_text());assert not guard['scoring_disabled']and guard['monitor_error']is None and guard['observer_complete'];assert c['validation_frame_cache_mb']==128 and c['prepared_identity_scoring']is True;assert not(H/'claims-paused').exists();assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items())
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:accepted={r[0]for r in db.execute("SELECT token FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?AND accepted_at<?",(window['window_start_utc'],window['window_end_utc']))}
passed=set()
for f in(D/'cache-audit').glob('*.json'):
 a=json.loads(f.read_text());m=a['metrics'];assert m.get('peak_bytes',0)<=128*1024**2
 if m.get('enabled'):
  limits=a['resources'];assert {k:limits[k]for k in ['memory.max','memory.swap.max','cpu.max']}=={'memory.max':'1610612736','memory.swap.max':'0','cpu.max':'100000 100000'};events=dict(l.split()for l in limits['memory.events'].splitlines());assert int(events['oom'])==int(events['oom_kill'])==0
 if a['token']in accepted and m.get('enabled')and m.get('hits',0)>0 and m.get('completed')and m.get('frames_cleared')and a['error']is None:passed.add(a['token'])
assert len(passed)>=3
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
 assert db.execute("SELECT state FROM identity_analysis_jobs WHERE catalog_id=42669").fetchone()[0]=='done'
 token=json.loads((P/'lease.json').read_text())['token'];assert db.execute('SELECT status FROM pc_helper_leases WHERE token=?',(token,)).fetchone()[0]=='accepted'
c['validation_cache_audit_directory']='';t=H/'config.frame-cache-finish.json';t.write_text(json.dumps(c,indent=2));os.chmod(t,0o600);os.replace(t,H/'config.json')
result={'utc':time.time(),'cache_mb':128,'prepared_scoring':True,'accepted_clips_with_verified_hits_and_cleanup':len(passed),'pilot_only_audit_disabled':True,'live_cgroup_limits_verified':True,'claims_paused':False,'pi_threads':1,'dell_workers':3,'source_pins':len(c['source_sha256']),'services':{}}
for ep in ['health','about']:
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 result[ep]={k:v.get(k)for k in(['status','catalog_available','blink_connected']if ep=='health'else['version','date_updated'])}
for u in ['blink-dvr','blink-identity','blink-pi-standby','smbd']:
 s=subprocess.check_output(['systemctl','show',u,'-p','MainPID','-p','NRestarts','-p','ActiveState'],text=True);assert 'ActiveState=active'in s;result['services'][u]=s
assert result['health']['status']=='ok'and result['about']['version']=='1.2.139'
(P/'final-verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
PY
