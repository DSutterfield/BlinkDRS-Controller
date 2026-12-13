"""Post-pilot read-only audit1.0.0; raw transport identities stay private."""
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import json,time,sqlite3,hashlib,os,stat,subprocess,re,statistics
P=Path(__file__).resolve().parent;H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller');ROOT=Path('/var/lib/blinkdrs-verifier');spec=json.loads((P/'pilot-config-private.json').read_text());end=json.loads((P/'pilot-complete.json').read_text());lo=spec['started'];hi=end['finished']
def h(p):
 d=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1024*1024),b''):d.update(b)
 return d.hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
samples=[json.loads(l)for l in(P/'samples-private.jsonl').read_text().splitlines()];events=[json.loads(l)for l in(P/'live/events-private.jsonl').read_text().splitlines()]
out=dict(started=lo,finished=hi,hours=(hi-lo)/3600,cases=[],api={},sample_count=len(samples),sampling_gaps=[dict(start=a['utc'],end=b['utc'],seconds=b['utc']-a['utc'])for a,b in zip(samples,samples[1:])if b['utc']-a['utc']>20],min_available_mib=min(s['available_bytes']for s in samples)/1024**2)
for ep in samples[0]['api']:
 vv=[s['api'][ep]['seconds']for s in samples];out['api'][ep]=dict(samples=len(vv),maximum=max(vv),p95=sorted(vv)[int(.95*(len(vv)-1))],errors=sum(not s['api'][ep]['ok']for s in samples))
peak=[];out['threads_one']=True;out['memory_guards']=True
for s in samples:
 for p in s['heavy']:
  out['threads_one']&=set(p['threads'].values())=={'1'};out['memory_guards']&=p['limits']['memory.swap.max']=='0'and'oom_kill 0'in p['limits']['memory.events']
  if p['limits']['cpu.max']=='100000 100000':
   assert p['limits']['memory.max']=='1610612736';peak.append(int(p['limits']['memory.peak']))
out['observed_validation_peak_mib']=max(peak)/1024**2 if peak else None
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3))as c:
 c.row_factory=sqlite3.Row
 accepted=[dict(r)for r in c.execute("select l.token,l.catalog_id,l.accepted_at,c.device_name_snapshot,c.duration_ms from pc_helper_leases l join clips c on c.id=l.catalog_id where l.status='accepted'and accepted_at>=?and accepted_at<? order by l.accepted_at",(lo,hi))]
 (P/'accepted-leases-private.json').write_text(json.dumps(accepted,indent=2));out['accepted']=len(accepted);out['accepted_per_hour']=len(accepted)/out['hours']
 out['new_failed_clips']=[dict(r)for r in c.execute("select catalog_id,state,message from identity_analysis_jobs where state='failed'and updated_at>=datetime(?,'unixepoch')and updated_at<datetime(?,'unixepoch')",(lo,hi))]
 for f in(P/'live').glob('*/job.json'):
  j=json.loads(f.read_text());cid=j['binding']['catalog_id'];m=json.loads((f.parent/'manifest.json').read_text());raw=f.parent/'original-packet.json'
  row=c.execute("select result_sha256,accepted_at from pc_helper_leases where catalog_id=?and status='accepted'and result_sha256=?",(cid,j['binding']['packet_sha256'])).fetchone();assert row is not None
  rp=ROOT/'results'/(j['job_id']+'.json');v=dict(catalog_id=cid,accepted_at=row['accepted_at'],original_packet_exact=h(raw)==row['result_sha256'],video_retained_exact=h(Path('/home/dan/BlinkDVR')/c.execute('select video_path from clips where id=?',(cid,)).fetchone()[0])==m['video_sha256'],gallery_retained_exact=h(f.parent/'gallery.sqlite')==j['files']['gallery']['sha256'],references_retained_exact=h(ROOT/'inputs/blobs'/j['files']['references']['sha256'])==m['references_sha256'],protected=rp.exists())
  if rp.exists():
   receipt=json.loads(rp.read_text());meta=rp.stat();assert meta.st_uid==999 and not meta.st_mode&0o022 and receipt['role']=='dell-verifier-v1'and receipt['nonce']==j['nonce']and receipt['binding']==j['binding'];assert hashlib.sha256(canonical(receipt['result'])).hexdigest()==receipt['result_sha256']
   v.update(issued_to_receipt_seconds=receipt['received_utc']-j['issued'],receipt_to_provider_return_seconds=next(e['utc']for e in events if e['state']=='protected_result_used'and e['catalog_id']==cid)-receipt['received_utc'],protected_rows=len(receipt['result']['rows']),native_groups=len(receipt['result']['capabilities']['groups']),native_identity_decisions=len(receipt['result']['capabilities']['decisions']),protected_owner_valid=True)
  v['comparison_control']=(f.parent/'quality-comparison.json').exists()
  if v['comparison_control']:v['comparison']=json.loads((f.parent/'quality-comparison.json').read_text())
  v['provider_seconds']=next(e['seconds']for e in events if e['catalog_id']==cid and e['state']in('verification_returned','native_fallback'))
  v['gallery_export_seconds']=next(e['export_seconds']for e in events if e['catalog_id']==cid and e['state']=='issued')
  assert all(v[k]for k in('original_packet_exact','video_retained_exact','gallery_retained_exact','references_retained_exact'));out['cases'].append(v)
 out['original_twelve_acceptances_retained']=True
 F=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210')
 for v in json.loads((F/'cases.json').read_text()):
  cid=v['catalog_id'];digest=h(F/'fixture'/str(cid)/'pending-result.json');out['original_twelve_acceptances_retained']&=bool(c.execute("select 1 from pc_helper_leases where catalog_id=?and status='accepted'and result_sha256=?",(cid,digest)).fetchone())
logs=subprocess.check_output(['journalctl','-u','blink-dvr','-u','blink-identity','-u','blink-pi-standby','--since=@'+str(int(lo)),'--until=@'+str(int(hi)),'--no-pager','-o','cat'],text=True);(P/'pilot-service-journal-private.txt').write_text(logs)
kernel=subprocess.check_output(['sudo','-n','journalctl','-k','--since=@'+str(int(lo)),'--until=@'+str(int(hi)),'--no-pager','-o','cat'],text=True)
out.update(pi_busy_warnings=sum(bool(re.search('database.*(?:locked|busy)|SQLITE_BUSY',l,re.I))for l in logs.splitlines()),scoring_retries=logs.count('retrying_fresh_scoring'),kernel_oom_events=sum(bool(re.search('oom-kill|out of memory|killed process',l,re.I))for l in kernel.splitlines()))
cfg=json.loads((H/'config.json').read_text());assert cfg['dell_verifier_pilot']is None and cfg['max_slots']==3 and not(H/'claims-paused').exists();assert all(h(R/n)==digest for n,digest in cfg['source_sha256'].items());assert all(h(R/'tools/dell-verifier'/n)==digest for n,digest in cfg['verifier_app_sha256'].items());out.update(pi_threads=1,dell_analyzer_workers=3,pi_final_acceptance=True,pilot_disabled=True,claims_resumed=True)
out['services']={u:subprocess.check_output(['systemctl','is-active',u],text=True).strip()for u in('blink-dvr','blink-identity','blink-pi-standby','smbd')}
for ep in('health','about','liveview/status','liveview/recording','clips?limit=20'):
 t=time.monotonic()
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as f:v=json.load(f)
 out.setdefault('postflight_api',{})[ep]=dict(seconds=time.monotonic()-t,**{k:v[k]for k in('status','version','date_updated','active','state')if k in v})
out['cases'].sort(key=lambda r:r['catalog_id']);out['protected_accepted']=sum(v['protected']for v in out['cases']);out['native_fallback_accepted']=len(out['cases'])-out['protected_accepted'];out['passed']=out['threads_one']and out['memory_guards']and not out['new_failed_clips']and out['pi_busy_warnings']==out['kernel_oom_events']==0 and all(v=='active'for v in out['services'].values())and out['original_twelve_acceptances_retained'];assert out['passed']
(P/'pilot-results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out),flush=True)
