from pathlib import Path
import json,time,hashlib,statistics,zipfile
P=Path(__file__).resolve().parent
def read(n):return json.loads((P/n).read_text(encoding='utf-8-sig'))
z=zipfile.ZipFile(P/'live-evidence.zip');manifest=json.loads(z.read('live-evidence-hashes.json'))
for n,h in manifest.items():assert hashlib.sha256(z.read(n)).hexdigest()==h
rows=[json.loads(l)for l in z.read('live-samples.jsonl').splitlines()]
col=json.loads(z.read('live-collection.json'));start=read('coordinator-state.json')['utc'];end=read('pilot-window.json')['end'];samples=[r for r in rows if start<=r['utc']<=end]
events=[];malformed=0
for l in(P/'rpc-events.jsonl').read_text(encoding='utf-8-sig').splitlines():
 try:events.append(json.loads(l))
 except ValueError:malformed+=1
claims={e['token']:e for e in events if e['action']=='claim'and e.get('catalog_id')and e.get('server_ok')is True}
jobs=[]
for a in col['accepted']:
 if not(start<=a['accepted_at']<=end):continue
 claim=claims.get(a['token']);cs=[e for e in events if e['action']=='commit'and e.get('token')==a['token']and e.get('server_status')=='accepted'];c=cs[-1]if cs else{}
 jobs.append(dict(catalog_id=a['catalog_id'],accepted_job_state=a['job']['state'],claim_to_accept_seconds=a['accepted_at']-claim['started_utc']if claim else None,post_claim_to_accept_seconds=a['accepted_at']-claim['utc']if claim else None,claim_service_seconds=claim['pi_service_seconds']if claim else None,claim_gate_seconds=claim['gate_wait_seconds']if claim else None,pre_pi_seconds=c['started_utc']-claim['utc']if claim and c else None,commit_service_seconds=c.get('pi_service_seconds'),commit_gate_seconds=c.get('gate_wait_seconds'),scoring_retries=c.get('scoring_retries')))
def distribution(values):
 v=sorted(values);return dict(count=len(v),median=statistics.median(v),p95=v[min(len(v)-1,int(len(v)*.95))],maximum=max(v))if v else None
overlap=[r for r in samples if any(p['kind']=='claim'for p in r['processes'])and any(p['kind']=='commit'for p in r['processes'])]
prep=[p for r in samples for p in r['processes']if p['kind']=='claim'];commits=[p for r in samples for p in r['processes']if p['kind']=='commit']
assert samples and jobs
api={ep:distribution(r['api'][ep]['seconds']*1000 for r in samples)for ep in samples[0]['api']}
errors=[r for r in samples if any(a.get('error')for a in r['api'].values())]
multi=any(sum(p['kind']=='commit'for p in r['processes'])>1 or sum(p['kind']=='claim'for p in r['processes'])>1 for r in samples)
oom=sum(int(l.split()[1])for p in prep+commits for l in p['limits']['memory.events'].splitlines()if l.startswith('oom_kill '))
eventerrors=[dict(action=e['action'],error=e.get('error'),server_error=e.get('server_error'))for e in events if start<=e['utc']<=end and(e.get('error')or e.get('server_ok')is False)]
out=dict(passed=bool(overlap)and not errors and not multi and not oom and not col['failed']and not eventerrors,wrapper_version='1.1.8',start_utc=start,end_utc=end,window_minutes=(end-start)/60,accepted=len(jobs),accepted_clips_per_hour=len(jobs)*3600/(end-start),jobs=jobs,claim_to_accept_seconds=distribution(j['claim_to_accept_seconds']for j in jobs if j['claim_to_accept_seconds']is not None),over_600_seconds=[j['catalog_id']for j in jobs if(j['claim_to_accept_seconds']or 0)>=600],actual_claim_commit_overlap=bool(overlap),overlap_samples=len(overlap),sample_interval_seconds=4,maximum_heavy_validators=max(sum(p['kind']=='commit'for p in r['processes'])for r in samples),maximum_preparers=max(sum(p['kind']=='claim'for p in r['processes'])for r in samples),preparation_peak_mib=max((int(p['limits']['memory.peak'])for p in prep),default=0)/1048576,validation_peak_mib=max((int(p['limits']['memory.peak'])for p in commits),default=0)/1048576,minimum_host_available_mib=min(r['available_bytes']for r in samples)/1048576,api_ms=api,failed_jobs=col['failed'],rpc_errors=eventerrors,api_failed_samples=len(errors),oom_kills=oom,database_busy_warnings_during_observer=col['database_busy_count'],scoring_retries=sum(j['scoring_retries']or 0 for j in jobs),threads=1,dell_workers=3,pet_cache_mb=8,recognition_algorithms_and_configuration_unchanged=True,partial_rpc_rows=malformed,limitations=['Short uncontrolled live pilot; clip mix and startup affect rate. Not an overnight capacity comparison.','Claim-to-accept includes reference preparation and all queues; post-claim timing is also retained.','No inference code/model/threshold/precision/frame changes; exact isolated publication/queue checks preserve semantics.'])
previous=json.loads((P.parent/'pi-doorway-20261210/live-analysis.json').read_text(encoding='utf-8'))
out['previous_doorway_pilot']=dict(accepted=previous['accepted'],window_minutes=previous['window_minutes'],accepted_clips_per_hour=previous['accepted_clips_per_hour'],comparison='Different clip mix; not a matched capacity or overnight comparison')
out['retained_drain_clips_accepted']=[cid for cid in(43023,43024,43025)if any(a['catalog_id']==cid and a['job']['state']=='done'for a in col['accepted'])]
out['monitor_version']='1.1.3';out['local_proposal_threads']=2;out['pi_proposal_threads']=1;out['private_compute_improvement_percent']=12.88383955416614
out['pilot_accepted_claim_gate_seconds']=distribution(claims[a['token']]['gate_wait_seconds']for a in col['accepted']if start<=a['accepted_at']<=end and a['token']in claims)
out['passed']=out['passed']and len(out['retained_drain_clips_accepted'])==3
metadata={r['id']:r for r in col['clip_metadata']}
for j in out['jobs']:
 m=metadata.get(j['catalog_id'],{});j['camera']=m.get('device_name_snapshot');j['source_clip_seconds']=(m['duration_ms']/1000)if m.get('duration_ms')is not None else None
out['previous_pilot_clip_metadata']=[metadata[cid]for cid in(43011,43012,43013,43014,43015,43016,43017)if cid in metadata]
(P/'live-analysis.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
