from pathlib import Path
from urllib.request import urlopen
import json,time,sqlite3,subprocess,hashlib,re
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-validation-queue-20261210');R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');out={'utc':time.time(),'api':{}}
assert json.loads((P/'state.json').read_text())['own_pause_released'];assert not(H/'claims-paused').exists()
cfg=json.loads((H/'config.json').read_text());assert cfg['max_slots']==3 and cfg['prepared_identity_scoring']is True and cfg['validation_frame_cache_mb']==128
pins=json.loads((P/'pi-source-hashes.json').read_text());assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in pins.items());out['unchanged_pi_source_files']=len(pins)
for ep in('health','about','liveview/status','liveview/recording','clips?limit=20'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 out['api'][ep]={'ms':1000*(time.monotonic()-t),**{k:v[k]for k in('status','version','active','state')if k in v}}
assert out['api']['health']['status']=='ok'and out['api']['about']['version']=='1.2.139'
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as c:
 c.row_factory=sqlite3.Row;out['two_clips']=[]
 for cid in(43027,43028):
  raw=(P/str(cid)/'pending-result.json').read_bytes();row=c.execute("SELECT status,result_sha256 FROM pc_helper_leases WHERE catalog_id=? AND status='accepted'",(cid,)).fetchone();job=c.execute('SELECT state FROM identity_analysis_jobs WHERE catalog_id=?',(cid,)).fetchone();assert row and row['result_sha256']==hashlib.sha256(raw).hexdigest()and job['state']=='done';out['two_clips'].append({'catalog_id':cid,'accepted':True,'state':'done','retained_packet_sha256_exact':True})
 out['active_catalog_ids']=[r[0]for r in c.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
 out['new_failed_jobs']=[dict(r)for r in c.execute("SELECT catalog_id,state,message FROM identity_analysis_jobs WHERE state='failed'AND updated_at>=datetime(?,'unixepoch')",(1796934709,))]
out['services']={n:dict(x.split('=',1)for x in subprocess.check_output(['systemctl','show',n,'-p','ActiveState','-p','MainPID'],text=True).splitlines())for n in('blink-dvr','blink-identity','blink-pi-standby','smbd')};assert all(v['ActiveState']=='active'for v in out['services'].values())
logs=subprocess.check_output(['journalctl','-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby','--since','@1796934709','--no-pager','-o','cat'],text=True)
out['database_busy_warnings']=sum(bool(re.search('database.*(?:locked|busy)|SQLITE_BUSY',l,re.I))for l in logs.splitlines());out['scoring_retries']=logs.count('retrying_fresh_scoring');out['claims_paused']=False
out['passed']=not out['new_failed_jobs'];(P/'final-check.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
