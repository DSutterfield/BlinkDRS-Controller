"""Read-only bounded pilot/control export. No job or catalog updates."""
from pathlib import Path
from urllib.request import urlopen
import json,sqlite3,subprocess,time,hashlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/frame-cache-pilot-20261209');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller')
for label in ['control','pilot']:
 D=P/label;c=json.loads((D/'config.json').read_text());assert json.loads((D/'complete.json').read_text())['cutoff_snapshot_written'];lo=c['window_start_utc'];hi=c['window_end_utc'];out={'window_start_utc':lo,'window_end_utc':hi,'seconds':hi-lo}
 for kind,args in [('production',['-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby']),('kernel',['-k'])]:
  raw=subprocess.check_output(['sudo','-n','journalctl',*args,'--since','@'+str(lo),'--until','@'+str(hi),'--no-pager','-o','json'],text=True);(D/(kind+'-journal.jsonl')).write_text(raw)
 with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
  db.row_factory=sqlite3.Row;out['accepted_leases']=[dict(r)for r in db.execute("SELECT token,catalog_id,owner,accepted_at FROM pc_helper_leases WHERE status='accepted' AND accepted_at>=? AND accepted_at<? ORDER BY accepted_at",(lo,hi))]
  ids=[r['catalog_id']for r in out['accepted_leases']]
  out['accepted_catalog']=[dict(r)for r in db.execute('SELECT * FROM identity_analysis_jobs WHERE catalog_id IN('+','.join('?'for _ in ids)+')',ids)]if ids else[]
  out['accepted_clip_metadata']=[dict(r)for r in db.execute('SELECT id,device_name_snapshot,duration_ms,file_size_bytes FROM clips WHERE id IN('+','.join('?'for _ in ids)+')',ids)]if ids else[]
 (D/'postflight.json').write_text(json.dumps(out,indent=2))
lo=json.loads((P/'control/config.json').read_text())['window_end_utc'];hi=json.loads((P/'pilot/config.json').read_text())['window_start_utc']
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
 db.row_factory=sqlite3.Row;transition=dict(window_start_utc=lo,window_end_utc=hi,accepted=db.execute("SELECT count(*)FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?AND accepted_at<?",(lo,hi)).fetchone()[0],new_failed_jobs=[dict(r)for r in db.execute("SELECT catalog_id,state,message,updated_at FROM identity_analysis_jobs WHERE state='failed'AND updated_at>=datetime(?,'unixepoch')AND updated_at<datetime(?,'unixepoch')",(lo,hi))])
(P/'qualification-transition.json').write_text(json.dumps(transition,indent=2))
final={'utc':time.time(),'claims_paused':(H/'claims-paused').exists(),'services':{},'cache_mb':json.loads((H/'config.json').read_text())['validation_frame_cache_mb']}
for u in ['blink-dvr','blink-identity','blink-pi-standby','smbd']:final['services'][u]=subprocess.check_output(['systemctl','show',u,'-p','MainPID','-p','NRestarts','-p','ActiveState'],text=True)
for e in ['about','health']:
 with urlopen('http://127.0.0.1:8000/api/v1/'+e,timeout=3)as r:v=json.load(r)
 final[e]={k:v.get(k)for k in(['version','date_updated']if e=='about'else['status','blink_connected','blink_cloud_reachable','internet_reachable','catalog_available','last_poll_error'])}
c=json.loads((H/'config.json').read_text());final['source_pins']=len(c['source_sha256']);final['source_hashes_exact']=all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items());final['max_slots']=c['max_slots'];final['pi_worker_one_thread']="BLINK_AI_THREADS='1', BLINK_AI_CV_THREADS='1', BLINK_PROPOSAL_THREADS='1'"in(R/'pi_fallback_worker.py').read_text()
(P/'postflight.json').write_text(json.dumps(final,indent=2));print(json.dumps(final))
