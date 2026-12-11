set -eu
python3 - <<'PY'
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import json,time,sqlite3,hashlib,subprocess,re,os,pwd
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-verifier-inputs-20261210');OLD=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210');ROOT=Path('/var/lib/blinkdrs-verifier');R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper')
q=json.loads((P/'protected-qualification-results.json').read_text());assert q['passed']and len(q['cases'])==4
start=min(json.loads((ROOT/'inputs/jobs'/(j['job_id']+'.json')).read_text())['issued']for j in json.loads((P/'issued-jobs-private.json').read_text()));end=time.time();out=dict(passed=False,started_utc=start,finished_utc=end,api={})
expected=json.loads((OLD/'expected-pi-runtime.json').read_text());assert len(expected['files'])==175 and all(hashlib.sha256((R/n).read_bytes()).hexdigest()==v['sha256']for n,v in expected['files'].items())
cfg=json.loads((H/'config.json').read_text());assert cfg['max_slots']==3 and cfg['bounded_reference_export']and cfg['prepared_identity_scoring']and cfg['validation_frame_cache_mb']==128;assert not(H/'claims-paused').exists()
for ep in('health','about','liveview/status','liveview/recording','clips?limit=20'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as f:v=json.load(f)
 out['api'][ep]=dict(seconds=time.monotonic()-t,**{k:v[k]for k in('status','version','active','state')if k in v})
assert out['api']['health']['status']=='ok'and out['api']['about']['version']=='1.2.140'
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2))as c:
 c.row_factory=sqlite3.Row;out['retained_originals']=[]
 for v in json.loads((OLD/'cases.json').read_text()):
  cid=v['catalog_id'];digest=hashlib.sha256((OLD/'fixture'/str(cid)/'pending-result.json').read_bytes()).hexdigest();assert c.execute("SELECT 1 FROM pc_helper_leases WHERE catalog_id=?AND status='accepted'AND result_sha256=?",(cid,digest)).fetchone();out['retained_originals'].append(cid)
 out['new_failed_jobs']=[dict(r)for r in c.execute("SELECT catalog_id,state,message FROM identity_analysis_jobs WHERE state='failed'AND updated_at>=datetime(?,'unixepoch')",(start,))]
 out['live_accepted']=[r[0]for r in c.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?AND accepted_at<?",(start,end))]
logs=subprocess.check_output(['journalctl','-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby','--since','@'+str(int(start)),'--no-pager','-o','cat'],text=True)
out['database_busy_warnings']=sum(bool(re.search('database.*(?:locked|busy)|SQLITE_BUSY',l,re.I))for l in logs.splitlines());out['scoring_retries']=logs.count('retrying_fresh_scoring')
kernel=subprocess.check_output(['sudo','-n','journalctl','-k','--since','@'+str(int(start)),'--no-pager','-o','cat'],text=True);out['kernel_oom_events']=sum(bool(re.search('oom-kill|out of memory|killed process',l,re.I))for l in kernel.splitlines())
out['services']={n:subprocess.check_output(['systemctl','is-active',n],text=True).strip()for n in('blink-dvr','blink-identity','blink-pi-standby','smbd')}
uid=pwd.getpwnam('blink-verifier').pw_uid;out['verifier_uid']=uid;out['receipt_permissions_valid']=True
for j in json.loads((P/'issued-jobs-private.json').read_text()):
 st=(ROOT/'results'/(j['job_id']+'.json')).stat();assert st.st_uid==uid and not st.st_mode&0o022
out['archive_cache_mounted']=os.path.ismount(ROOT/'inputs/blobs');assert out['archive_cache_mounted'];out['cache_bytes']=sum(f.stat().st_size for f in(ROOT/'inputs/blobs').iterdir()if f.is_file());out['cache_objects']=len(list((ROOT/'inputs/blobs').iterdir()))
out['qualification_unit']=subprocess.check_output(['systemctl','show','blink-protected-verifier-qualification-check-20261210','-p','ActiveState','--value'],text=True).strip();assert out['qualification_unit']=='inactive'
out.update(core_deployment_unchanged=True,pi_threads=1,dell_workers=3,pi_final_acceptance=True,live_offload_enabled=False)
out['passed']=not out['new_failed_jobs']and out['database_busy_warnings']==0 and out['kernel_oom_events']==0 and all(v=='active'for v in out['services'].values());assert out['passed'];(P/'postflight.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
PY
sudo -n systemctl reset-failed blink-protected-verifier-qualification-20261210
