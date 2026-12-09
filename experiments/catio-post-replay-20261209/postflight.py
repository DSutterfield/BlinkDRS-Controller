"""Bounded live verification export, no catalog updates."""
from pathlib import Path
from urllib.request import urlopen
import sqlite3,json,time,subprocess,hashlib,zipfile
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');D=P/'live';H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller');cfg=json.loads((D/'config.json').read_text());assert json.loads((D/'complete.json').read_text())['cutoff_snapshot_written'];lo=cfg['window_start_utc'];hi=cfg['window_end_utc'];out={'utc':time.time(),'window_start_utc':lo,'window_end_utc':hi,'services':{}}
for label,args in [('production',['-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby']),('kernel',['-k'])]:(D/(label+'-journal.jsonl')).write_text(subprocess.check_output(['sudo','-n','journalctl',*args,'--since','@'+str(lo),'--until','@'+str(hi),'--no-pager','-o','json'],text=True))
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
 db.row_factory=sqlite3.Row;accepted=[dict(r)for r in db.execute("SELECT token,catalog_id,owner,accepted_at FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?AND accepted_at<? ORDER BY accepted_at",(lo,hi))];ids=[r['catalog_id']for r in accepted];out['accepted']=accepted
 out['clip_metadata']=[dict(r)for r in db.execute('SELECT id,device_name_snapshot,duration_ms,file_size_bytes FROM clips WHERE id IN('+','.join('?'for _ in ids)+')',ids)]if ids else[]
 original=json.loads((P/'lease.json').read_text());row=db.execute('SELECT status,accepted_at,result_sha256 FROM pc_helper_leases WHERE token=?',(original['token'],)).fetchone();out['original_catio_receipt']=dict(row);out['original_catio_job']=dict(db.execute('SELECT catalog_id,state,message,updated_at FROM identity_analysis_jobs WHERE catalog_id=42669').fetchone());out['active_leases']=[dict(r)for r in db.execute("SELECT catalog_id,owner FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
 media=(Path('/home/dan/BlinkDVR')/db.execute('SELECT video_path FROM clips WHERE id=42669').fetchone()[0]).resolve();assert media.is_relative_to('/home/dan/BlinkDVR')
 out['original_media_sha_exact']=hashlib.sha256(media.read_bytes()).hexdigest()==json.loads((P/'manifest.json').read_text())['video_sha256'];assert out['original_media_sha_exact']
for u in ['blink-dvr','blink-identity','blink-pi-standby','smbd']:out['services'][u]=subprocess.check_output(['systemctl','show',u,'-p','MainPID','-p','NRestarts','-p','ActiveState'],text=True)
for e in ['about','health']:
 with urlopen('http://127.0.0.1:8000/api/v1/'+e,timeout=3)as r:v=json.load(r)
 out[e]={k:v.get(k)for k in(['version','date_updated']if e=='about'else['status','catalog_available','blink_connected','blink_cloud_reachable','last_poll_error'])}
c=json.loads((H/'config.json').read_text());out.update(source_pins=len(c['source_sha256']),source_hashes_exact=all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items()),prepared_scoring=c['prepared_identity_scoring'],cache_mb=c['validation_frame_cache_mb'],max_slots=c['max_slots'],claims_paused=(H/'claims-paused').exists());(P/'postflight.json').write_text(json.dumps(out,indent=2))
files=[]
for n in ['packet-sha.json','setup.json','fence-result.json','fence-profile.txt','snapshot-result.json','qualification.json','candidate-hashes.json','postflight.json','pi-deploy-result.json','baseline2-observer.json','candidate1-observer.json','candidate2-observer.json','baseline2-samples.jsonl','candidate1-samples.jsonl','candidate2-samples.jsonl']:
 if(P/n).exists():files.append(P/n)
files.extend((P/'runs').glob('*/result.json'));files.extend(f for f in D.iterdir()if f.is_file()and f.suffix in('.json','.jsonl'));files.extend((D/'cache-audit').glob('*.json'));manifest={str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest()for f in files};(P/'evidence-manifest.json').write_text(json.dumps(dict(utc=time.time(),files=manifest),indent=2))
with zipfile.ZipFile(P/'evidence.zip','w',zipfile.ZIP_DEFLATED)as z:
 for f in files+[P/'evidence-manifest.json']:z.write(f,str(f.relative_to(P)))
print(json.dumps(dict(evidence_files=len(files),accepted=len(accepted),prepared_scoring=out['prepared_scoring'],source_hashes_exact=out['source_hashes_exact'],original_catio_status=out['original_catio_receipt']['status'])))
