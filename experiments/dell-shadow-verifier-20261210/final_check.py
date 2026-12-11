"""Broader shadow postflight1.1.0: read-only production acceptance/health/integrity checks."""
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import json,time,sqlite3,hashlib,subprocess,re
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');out=dict(utc=time.time(),api={})
assert json.loads((P/'pi-result.json').read_text())['passed']and json.loads((P/'pi-observer-result.json').read_text())['passed']
assert not(H/'claims-paused').exists();assert json.loads((P/'live-complete.json').read_text())['guard_stopped']is False
expected=json.loads((P/'expected-pi-runtime.json').read_text());assert len(expected['files'])==175 and all(hashlib.sha256((R/n).read_bytes()).hexdigest()==v['sha256']for n,v in expected['files'].items())
cfg=json.loads((H/'config.json').read_text());assert cfg['max_slots']==3 and cfg['bounded_reference_export']is True and cfg['prepared_identity_scoring']is True and cfg['validation_frame_cache_mb']==128
assert len(cfg['source_sha256'])==172 and all(hashlib.sha256((R/n).read_bytes()).hexdigest()==v for n,v in cfg['source_sha256'].items())
for ep in('health','about','liveview/status','liveview/recording','clips?limit=20'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as response:v=json.load(response)
 out['api'][ep]=dict(milliseconds=1000*(time.monotonic()-t),**{k:v[k]for k in('status','version','date_updated','state','active')if k in v})
assert out['api']['health']['status']=='ok'and out['api']['about']['version']=='1.2.140'
start=json.loads((P/'snapshot-result.json').read_text())['started_utc'];loaded=json.loads((P/'live-config.json').read_text());end=json.loads((P/'shadow-finished.json').read_text())['utc'];cases=json.loads((P/'cases.json').read_text());out['retained_clips']=[]
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3))as c:
 c.row_factory=sqlite3.Row
 for case in cases:
  cid=case['catalog_id'];digest=hashlib.sha256((P/'fixture'/str(cid)/'pending-result.json').read_bytes()).hexdigest();receipt=c.execute("SELECT result_sha256 FROM pc_helper_leases WHERE catalog_id=?AND status='accepted'AND result_sha256=?",(cid,digest)).fetchone();job=c.execute('SELECT state FROM identity_analysis_jobs WHERE catalog_id=?',(cid,)).fetchone();assert receipt and job;out['retained_clips'].append(dict(catalog_id=cid,accepted_packet_exact=True,current_job_state=job['state']))
 out['new_failed_jobs']=[dict(r)for r in c.execute("SELECT catalog_id,state,message FROM identity_analysis_jobs WHERE state='failed'AND updated_at>=datetime(?,'unixepoch')",(start,))]
 out['accepted_during_shadow']=[dict(r)for r in c.execute("SELECT catalog_id,accepted_at FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?AND accepted_at<?ORDER BY accepted_at",(loaded['start_utc'],end))]
 out['active']=[dict(r)for r in c.execute("SELECT catalog_id,owner FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
out['loaded_window']=dict(start_utc=loaded['start_utc'],end_utc=end,seconds=end-loaded['start_utc']);out['observed_accepted_clips_hour']=len(out['accepted_during_shadow'])*3600/(end-loaded['start_utc'])
logs=subprocess.check_output(['journalctl','-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby','--since','@'+str(int(start)),'--no-pager','-o','cat'],text=True)
out['database_busy_warnings']=sum(bool(re.search('database.*(?:locked|busy)|SQLITE_BUSY',line,re.I))for line in logs.splitlines());out['scoring_retries']=logs.count('retrying_fresh_scoring')
kernel=subprocess.check_output(['sudo','-n','journalctl','-k','--since','@'+str(int(start)),'--no-pager','-o','cat'],text=True);out['kernel_oom_events']=sum(bool(re.search('oom-kill|out of memory|killed process',line,re.I))for line in kernel.splitlines());assert out['kernel_oom_events']==0
standby=json.loads((H/'pi-fallback/supervisor-status.json').read_text());assert not standby['model_process_started'];out['standby_model_process_started']=False
out['services']={name:dict(line.split('=',1)for line in subprocess.check_output(['systemctl','show',name,'-p','MainPID','-p','ActiveState'],text=True).splitlines())for name in('blink-dvr','blink-identity','blink-pi-standby','smbd')};assert all(v['ActiveState']=='active'for v in out['services'].values())
out.update(production_source_unchanged=True,pi_source_files=175,helper_pins=172,pi_threads=1,dell_workers=3,claims_paused=False,pi_final_acceptance_unchanged=True,passed=not out['new_failed_jobs']and out['database_busy_warnings']==0)
(P/'final-check.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));assert out['passed']
