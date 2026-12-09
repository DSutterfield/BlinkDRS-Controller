"""Run on Pi after the overnight cutoff; preserve bounded evidence and all work."""
from pathlib import Path
from urllib.request import urlopen
import json,time,subprocess,sqlite3,hashlib,zipfile,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/scoring-overnight-20261209');cfg=json.loads((P/'observer-config.json').read_text());lo=cfg['window_start_utc'];hi=cfg['window_end_utc'];assert time.time()>=cfg['stop_utc'];assert json.loads((P/'complete.json').read_text())['cutoff_snapshot_written']
seen=set();counts={}
with(P/'overnight-journal.jsonl').open('w')as dest:
 for label,args in [('services',['-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby']),('kernel',['-k']),('observer',['-u','blink-scoring-overnight-20261209'])]:
  count=0
  for start in range(int(lo),int(hi),7200):
   end=min(start+7200,hi);r=subprocess.run(['sudo','-n','journalctl',*args,'--since=@'+str(start),'--until=@'+str(end),'--no-pager','-o','json'],capture_output=True,text=True,timeout=30);assert r.returncode==0
   for line in r.stdout.splitlines():
    row=json.loads(line);t=int(row['__REALTIME_TIMESTAMP'])/1e6;cursor=row['__CURSOR']
    if not lo<=t<hi or cursor in seen:continue
    seen.add(cursor);row['_audit_source']=label;dest.write(json.dumps(row)+'\n');count+=1
  counts[label]=count
(P/'journal-coverage.json').write_text(json.dumps(dict(start=lo,end=hi,records=counts,full_bounded_chunks=True),indent=2))
H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller');c=json.loads((H/'config.json').read_text());cleanup_recovered=False
if c.get('validation_cache_audit_directory')==cfg['audit_directory']:
 c['validation_cache_audit_directory']='';t=H/'config.overnight-recover-cleanup.json';t.write_text(json.dumps(c,indent=2));os.chmod(t,0o600);os.replace(t,H/'config.json');cleanup_recovered=True
out=dict(utc=time.time(),prepared_scoring=c.get('prepared_identity_scoring'),frame_cache_mb=c.get('validation_frame_cache_mb'),max_slots=c.get('max_slots'),source_pins=len(c['source_sha256']),source_hashes_exact=all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items()),claims_paused=(H/'claims-paused').exists(),audit_directory=c.get('validation_cache_audit_directory'),audit_cleanup_recovered=cleanup_recovered,services={})
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as db:
 db.row_factory=sqlite3.Row;out['accepted_metadata']=[dict(r)for r in db.execute("SELECT l.token,l.catalog_id,l.owner,l.accepted_at,c.device_name_snapshot,c.duration_ms FROM pc_helper_leases l JOIN clips c ON c.id=l.catalog_id WHERE l.status='accepted'AND l.accepted_at>=?AND l.accepted_at<? ORDER BY l.accepted_at",(lo,hi))]
for ep in('health','about','liveview/status','liveview/recording'):
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
 out[ep]={k:v.get(k)for k in(['status','catalog_available','blink_connected','last_poll_error']if ep=='health'else['version','date_updated']if ep=='about'else['active','state'])}
for u in('blink-dvr','blink-identity','blink-pi-standby','smbd'):out['services'][u]=subprocess.check_output(['systemctl','show',u,'-p','MainPID','-p','ActiveState','-p','NRestarts'],text=True)
(P/'postflight.json').write_text(json.dumps(out,indent=2))
files=[P/n for n in('observer-config.json','setup.json','samples.jsonl','accepted-observations.jsonl','cutoff-snapshot.json','complete.json','audit-cleanup.json','postflight.json','overnight-journal.jsonl','journal-coverage.json')if(P/n).exists()];files+=list((P/'cache-audit').glob('*.json'))
manifest={str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest()for f in files};(P/'evidence-manifest.json').write_text(json.dumps(dict(utc=time.time(),files=manifest),indent=2))
with zipfile.ZipFile(P/'overnight-evidence.zip','w',zipfile.ZIP_DEFLATED)as z:
 for f in files+[P/'evidence-manifest.json']:z.write(f,str(f.relative_to(P)))
print(json.dumps(dict(files=len(files),accepted=len(out['accepted_metadata']),source_hashes_exact=out['source_hashes_exact'],audit_cleanup_recovered=cleanup_recovered)))
