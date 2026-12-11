"""Private handoff postflight1.0.0: read-only live production checks."""
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import json,time,sqlite3,hashlib,subprocess,re
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-offload-safety-20261210')
OLD=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210')
R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper')
start=json.loads((P/'window.json').read_text())['started_utc'];end=time.time();out=dict(started_utc=start,finished_utc=end,api={})
expected=json.loads((OLD/'expected-pi-runtime.json').read_text());assert len(expected['files'])==175
assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==v['sha256']for n,v in expected['files'].items())
cfg=json.loads((H/'config.json').read_text());assert cfg['max_slots']==3 and cfg['bounded_reference_export'] and cfg['prepared_identity_scoring'] and cfg['validation_frame_cache_mb']==128
assert len(cfg['source_sha256'])==172 and all(hashlib.sha256((R/n).read_bytes()).hexdigest()==v for n,v in cfg['source_sha256'].items())
assert not(H/'claims-paused').exists()
for ep in('health','about','liveview/status','liveview/recording','clips?limit=20'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as f:v=json.load(f)
 out['api'][ep]=dict(seconds=time.monotonic()-t,**{k:v[k]for k in('status','version','date_updated','state','active')if k in v})
assert out['api']['health']['status']=='ok' and out['api']['about']['version']=='1.2.140'
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2))as c:
 c.row_factory=sqlite3.Row;out['retained_accepted_packets']=[]
 for case in json.loads((OLD/'cases.json').read_text()):
  cid=case['catalog_id'];digest=hashlib.sha256((OLD/'fixture'/str(cid)/'pending-result.json').read_bytes()).hexdigest()
  assert c.execute("SELECT 1 FROM pc_helper_leases WHERE catalog_id=? AND status='accepted' AND result_sha256=?",(cid,digest)).fetchone()
  out['retained_accepted_packets'].append(dict(catalog_id=cid,original_hash_exact=True))
 out['new_failed_jobs']=[dict(r)for r in c.execute("SELECT catalog_id,state,message FROM identity_analysis_jobs WHERE state='failed' AND updated_at>=datetime(?,'unixepoch')",(start,))]
 out['accepted_in_window']=[dict(r)for r in c.execute("SELECT catalog_id,accepted_at FROM pc_helper_leases WHERE status='accepted' AND accepted_at>=? AND accepted_at<? ORDER BY accepted_at",(start,end))]
 out['active']=[dict(r)for r in c.execute("SELECT catalog_id,owner FROM pc_helper_leases WHERE status='leased' AND expires>?",(end,))]
logs=subprocess.check_output(['journalctl','-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby','--since','@'+str(int(start)),'--no-pager','-o','cat'],text=True)
out['database_busy_warnings']=sum(bool(re.search('database.*(?:locked|busy)|SQLITE_BUSY',line,re.I))for line in logs.splitlines())
out['scoring_retries']=logs.count('retrying_fresh_scoring')
kernel=subprocess.check_output(['sudo','-n','journalctl','-k','--since','@'+str(int(start)),'--no-pager','-o','cat'],text=True)
out['kernel_oom_events']=sum(bool(re.search('oom-kill|out of memory|killed process',line,re.I))for line in kernel.splitlines())
out['services']={n:dict(line.split('=',1)for line in subprocess.check_output(['systemctl','show',n,'-p','MainPID','-p','ActiveState'],text=True).splitlines())for n in('blink-dvr','blink-identity','blink-pi-standby','smbd')}
assert all(v['ActiveState']=='active'for v in out['services'].values())
assert not json.loads((H/'pi-fallback/supervisor-status.json').read_text())['model_process_started']
units=['blink-offload-safety-retry-20261210']+['blink-offload-restore-'+str(cid)+'-20261210'for cid in(43084,43087,43106,43111)]
out['private_units']={n:subprocess.check_output(['systemctl','show',n,'-p','ActiveState','--value'],text=True).strip()for n in units}
assert all(v=='inactive'for v in out['private_units'].values())
out.update(pi_source_files=175,helper_source_pins=172,pi_threads=1,dell_workers=3,claims_paused=False,pi_final_acceptance_unchanged=True,production_source_or_config_changed=False)
out['passed']=not out['new_failed_jobs'] and out['database_busy_warnings']==0 and out['kernel_oom_events']==0
(P/'postflight.json').write_text(json.dumps(out,indent=2));print(json.dumps(out));assert out['passed']
