"""Read-only postflight: retained packets, service/pin identity and live-window outcomes."""
from pathlib import Path
from urllib.request import urlopen
from contextlib import closing
import json,time,sqlite3,hashlib,subprocess,re
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');F=P.parent/'pi-validation-queue-20261210';cfg=json.loads((P/'live-config.json').read_text());out=dict(utc=time.time(),api={})
assert time.time()>=cfg['end_utc']and json.loads((P/'live-complete.json').read_text())['guard_stopped']is False
assert not(H/'claims-paused').exists()and not(P/'deploy-in-progress').exists()
c=json.loads((H/'config.json').read_text());assert c['bounded_reference_export']is True and c['prepared_identity_scoring']is True and c['validation_frame_cache_mb']==128 and c['max_slots']==3
assert len(c['source_sha256'])==172 and all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items())
out['settings']=dict(bounded_reference_export=True,prepared_scoring=True,frame_cache_mb=128,pi_threads=1,dell_workers=3,pins=172)
policy=json.loads((R/'.pi-standby-policy.json').read_text());old_policy=json.loads((P/'production-backup/standby-policy.json').read_text());assert {k:v for k,v in policy.items()if k!='source_sha256'}=={k:v for k,v in old_policy.items()if k!='source_sha256'}and policy['source_sha256']==c['source_sha256']
assert hashlib.sha256((R/'.pi-standby-policy.json').read_bytes()).hexdigest()in subprocess.check_output(['systemctl','show','blink-pi-standby','-p','ExecStart','--value'],text=True)
standby=json.loads((H/'pi-fallback/supervisor-status.json').read_text());assert not standby['model_process_started'];out['standby_policy_other_fields_preserved']=True
for ep in('health','about','liveview/status','liveview/recording','clips?limit=20'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as response:v=json.load(response)
 out['api'][ep]=dict(milliseconds=1000*(time.monotonic()-t),**{k:v[k]for k in('status','version','date_updated','active','state')if k in v})
assert out['api']['health']['status']=='ok'and out['api']['about']['version']=='1.2.140'and out['api']['about']['date_updated']=='2026-12-10'
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3))as db:
 db.row_factory=sqlite3.Row
 def accepted(start,end):return[dict(r)for r in db.execute("SELECT catalog_id,accepted_at FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=? AND accepted_at<? ORDER BY accepted_at",(start,end))]
 out['accepted']=accepted(cfg['start_utc'],cfg['end_utc']);out['accepted_clips_hour']=len(out['accepted'])*3600/(cfg['end_utc']-cfg['start_utc'])
 # Uninterrupted 45 minutes before the first heavy private comparison pause.
 out['baseline']=dict(start_utc=1796938000,end_utc=1796940700,accepted=accepted(1796938000,1796940700))
 out['baseline']['accepted_clips_hour']=len(out['baseline']['accepted'])*3600/2700
 out['failed_jobs']=[dict(r)for r in db.execute("SELECT catalog_id,state,message FROM identity_analysis_jobs WHERE state='failed'AND updated_at>=datetime(?,'unixepoch')",(cfg['start_utc'],))]
 out['retained_original_clips']=[]
 for cid in(43027,43028):
  raw=(F/str(cid)/'pending-result.json').read_bytes();receipt=db.execute("SELECT status,result_sha256 FROM pc_helper_leases WHERE catalog_id=?AND status='accepted'",(cid,)).fetchone();job=db.execute('SELECT state FROM identity_analysis_jobs WHERE catalog_id=?',(cid,)).fetchone();assert receipt and receipt['result_sha256']==hashlib.sha256(raw).hexdigest()and job['state']=='done';out['retained_original_clips'].append(dict(catalog_id=cid,accepted=True,packet_sha_exact=True))
 out['drained_clips']=[dict(r)for r in db.execute("SELECT l.catalog_id,l.status,j.state FROM pc_helper_leases l JOIN identity_analysis_jobs j USING(catalog_id)WHERE l.catalog_id IN(43091,43092,43093)ORDER BY l.catalog_id")]
 assert all(r['status']=='accepted'and r['state']=='done'for r in out['drained_clips'])
 out['active']=[dict(r)for r in db.execute("SELECT catalog_id,owner FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
out['services']={n:dict(x.split('=',1)for x in subprocess.check_output(['systemctl','show',n,'-p','ActiveState','-p','MainPID'],text=True).splitlines())for n in('blink-dvr','blink-identity','blink-pi-standby','smbd')};assert all(v['ActiveState']=='active'for v in out['services'].values());assert out['services']['blink-identity']['MainPID']=='1095'and out['services']['smbd']['MainPID']=='1143'
logs=subprocess.check_output(['journalctl','-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby','--since','@'+str(int(cfg['start_utc'])),'--until','@'+str(int(cfg['end_utc'])),'--no-pager','-o','cat'],text=True)
out['database_busy_warnings']=sum(bool(re.search('database.*(?:locked|busy)|SQLITE_BUSY',l,re.I))for l in logs.splitlines());out['scoring_retries']=logs.count('retrying_fresh_scoring')
out['passed']=not out['failed_jobs']and out['database_busy_warnings']==0 and out['scoring_retries']==0
(P/'final-check.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));assert out['passed']
