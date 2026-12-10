"""Freeze the matched baseline and diagnose long clips without replaying media."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import json,math,statistics,collections,re,hashlib
P=Path(__file__).resolve().parent;OLD=P.parent/'index-morning-20261209';CST=timezone(timedelta(hours=-6));BUSY=re.compile(r'(?:database|catalog)(?: is)? (?:busy|locked)|sqlite_busy|sqlite_locked',re.I)
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def rows(p):
 out=[]
 for l in p.read_text(encoding='utf-8-sig',errors='replace').splitlines():
  try:out.append(json.loads(l))
  except ValueError:pass
 return out
def stats(v):
 x=sorted(v);return dict(n=len(x),min=min(x),median=statistics.median(x),p95=x[math.ceil(.95*len(x))-1],max=max(x))if x else dict(n=0)
meta=read(P/'clip-metadata.json');metadata={r['catalog_id']:r for r in meta['accepted']}
def job_details(accepted,rpc,logroot,lo,hi):
 claims=collections.defaultdict(list);commits=collections.defaultdict(list);logged={}
 for r in rpc:
  if r.get('token')and r['action']=='claim':claims[r['token']].append(r)
  if r.get('token')and r['action']=='commit':commits[r['token']].append(r)
 for f in logroot.glob('slot-*.log*'):
  for l in f.read_text(encoding='utf-8-sig',errors='replace').splitlines():
   m=re.search(r'INFO Accepted clip (\d+) in ([\d.]+)s',l)
   if not m:continue
   try:t=datetime.strptime(l[:23],'%Y-%m-%d %H:%M:%S,%f').replace(tzinfo=CST).timestamp()
   except ValueError:continue
   if lo<=t<hi+10:logged[int(m[1])]=(float(m[2]),t)
 jobs=[]
 for a in accepted:
  cid=a['catalog_id'];token=a['token'];t=a['accepted_at'];cc=[r for r in claims[token]if r['utc']<=t+2];claim=cc[-1]if cc else None;cs=sorted([r for r in commits[token]if r['utc']<=t+10],key=lambda r:r['utc']);good=[r for r in cs if r.get('server_status')=='accepted'];last=good[-1]if good else None
  proxy=t-claim['utc']if claim else None;ll=logged.get(cid);client=ll[0]if ll and abs(ll[1]-t)<10 else None;elapsed=client if client is not None else proxy;first=cs[0]if cs else None;pre=(first.get('started_utc',first['utc']-first.get('total_seconds',0))-claim['utc'])if first and claim else None
  j=dict(catalog_id=cid,camera=metadata.get(cid,{}).get('device_name_snapshot'),duration_ms=metadata.get(cid,{}).get('duration_ms'),accepted_at=t,client_seconds=client,claim_response_to_accept_seconds=proxy,analysis_seconds=elapsed,duration_basis='client log'if client is not None else'claim-response proxy'if proxy is not None else'unavailable',pre_commit_dell_and_transfer_seconds=pre,gate_wait_seconds=sum(r['gate_wait_seconds']for r in cs if r.get('gate_wait_seconds')is not None)if cs else None,pi_service_seconds=sum(r['pi_service_seconds']for r in cs if r.get('pi_service_seconds')is not None)if cs and all(r.get('pi_service_seconds')is not None for r in cs)else None,commit_attempts=len(cs),scoring_retries=sum(r.get('scoring_retries',0)or 0 for r in cs),controller_pause_seconds=sum(r.get('controller_pause_seconds',0)or 0 for r in cs),accepted_rpc_found=last is not None)
  phase={k:j[k]for k in('pre_commit_dell_and_transfer_seconds','gate_wait_seconds','pi_service_seconds')if j[k]is not None};j['largest_measured_phase']=max(phase,key=phase.get)if phase else None;jobs.append(j)
 return jobs
cfg=read(P/'observer-config.json');lo=cfg['window_start_utc'];hi=cfg['window_end_utc'];cut=read(P/'cutoff-snapshot.json');post=read(P/'postflight.json');base=read(P.parent/'scoring-overnight-20261209/baseline-matched.json');samples=[s for s in rows(P/'samples.jsonl')if lo<=s['utc']<hi];allrpc=rows(P/'dell/rpc-events.jsonl');rpc=[r for r in allrpc if lo<=r['utc']<hi];accepted=cut['accepted'];jobs=job_details(accepted,allrpc,P/'dell',lo,hi);audits=collections.defaultdict(list)
for f in(P/'cache-audit').glob('*.json'):
 a=read(f);audits[a['token']].append(a)
for a,j in zip(accepted,jobs):
 aa=audits.get(a['token'],[]);j['replay_seconds']=sum(r['finished_utc']-r['started_utc']for r in aa)if aa else None;j['post_replay_seconds']=a['accepted_at']-max(r['finished_utc']for r in aa)if aa else None;j['replay_attempts']=len(aa);j['replay_errors']=[r['error']for r in aa if r['error']];j['cache_skipped_reasons']=[r['metrics']['skipped_reason']for r in aa if r['metrics'].get('skipped_reason')];j['carry_in']=bool(j['claim_response_to_accept_seconds']is not None and a['accepted_at']-j['claim_response_to_accept_seconds']<lo)
api={ep:dict(latency_seconds=stats([s['api'][ep]['seconds']for s in samples if ep in s['api']and s['api'][ep]['ok']]),failures=sum(ep in s['api']and not s['api'][ep]['ok']for s in samples))for ep in('health','clips?limit=20','liveview/status','liveview/recording')};procs=[p for s in samples for p in s['processes']if p['environment'].get('BLINK_ROUTE_SOURCE_IO_SECONDS')=='120'];journal=[r for r in rows(P/'overnight-journal.jsonl')if lo<=int(r['__REALTIME_TIMESTAMP'])/1e6<hi];slotlines=[]
for f in(P/'dell').glob('slot-*.log*'):
 for line in f.read_text(encoding='utf-8-sig',errors='replace').splitlines():
  try:t=datetime.strptime(line[:23],'%Y-%m-%d %H:%M:%S,%f').replace(tzinfo=CST).timestamp()
  except ValueError:continue
  if lo<=t<hi:slotlines.append(line)
long=[j for j in jobs if j['analysis_seconds']is not None and j['analysis_seconds']>=600];claims={r['token']:r for r in allrpc if r['action']=='claim'and r.get('token')};unfinished=[]
for a in cut['active']:
 cc=[r for r in claims.values()if r.get('catalog_id')==a['catalog_id']and r.get('owner')==a['owner']and r['utc']<hi];claim=max(cc,key=lambda r:r['utc'])if cc else None;age=hi-claim['utc']if claim else None;unfinished.append(dict(catalog_id=a['catalog_id'],owner=a['owner'],age_at_cutoff_seconds=age,long_at_cutoff=age>=600 if age is not None else None,carry_in=claim['utc']<lo if claim else None))
returned=[]
for r in rpc:
 if r['action']!='release':continue
 c=claims.get(r.get('token'));age=r['utc']-c['utc']if c else None;returned.append(dict(catalog_id=c.get('catalog_id')if c else None,reason=r.get('request_reason'),seconds_since_claim=age,long_attempt=age>=600 if age is not None else None))
now=dict(hours=11,accepted=len(accepted),unique_accepted=len({a['catalog_id']for a in accepted}),accepted_clips_per_hour=len({a['catalog_id']for a in accepted})/11,terminal_failed_jobs=cut['failed_jobs'],returned_attempts=returned,rpc_errors=dict(collections.Counter(r.get('server_error')or r.get('error')for r in rpc if r.get('server_error')or r.get('error'))),scoring_retries=sum(r.get('scoring_retries',0)or 0 for r in rpc),controller_pause_count=sum(r.get('controller_pause_count',0)or 0 for r in rpc),busy_warnings=dict(journals=sum(bool(BUSY.search(str(r.get('MESSAGE',''))))for r in journal),rpc=sum(bool(BUSY.search(json.dumps(r)))for r in rpc),slots=sum(bool(BUSY.search(line))for line in slotlines)),kernel_oom_messages=sum(r.get('_audit_source')=='kernel'and any(k in str(r.get('MESSAGE','')).lower()for k in('out of memory','oom-kill','killed process'))for r in journal),sample_count=len(samples),sample_gaps_seconds=stats([b['utc']-a['utc']for a,b in zip(samples,samples[1:])]),database_error_samples=sum('database_error'in s for s in samples),api=api,host_available_mib=stats([s['available_bytes']/1048576 for s in samples]),validation_observed_kernel_peak_mib=max((int(p['limits'].get('memory.peak','0'))for p in procs),default=0)/1048576,validation_sampled_current_mib=stats([int(p['limits']['memory.current'])/1048576 for p in procs if'memory.current'in p['limits']]),temperature_c=stats([s['temperature_c']for s in samples]),bad_thread_samples=sum(any(p['environment'].get(k)!='1'for k in('BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS'))for p in procs),bad_limits=sum(p['limits'].get('memory.max')!='1610612736'or p['limits'].get('memory.swap.max')!='0'or p['limits'].get('cpu.max')!='100000 100000'for p in procs),bad_operator_samples=sum(s.get('operator_settings',{}).get('prepared_identity_scoring')is not True or s.get('operator_settings',{}).get('validation_frame_cache_mb')!=128 or s.get('operator_settings',{}).get('claims_paused')is not False for s in samples),active_lease_counts=dict(collections.Counter(len(s.get('database',{}).get('active',[]))for s in samples)),empty_successful_claims=sum(r['action']=='claim'and r.get('server_ok')is True and not r.get('token')for r in rpc),cloud_connection_error_records=sum('connection error'in str(r.get('MESSAGE','')).lower()for r in journal),liveview_active_samples=sum(s['api']['liveview/status'].get('payload',{}).get('active')is True for s in samples),recording_active_samples=sum(s['api']['liveview/recording'].get('payload',{}).get('state','idle')not in('idle','saved')for s in samples),camera_mix=dict(collections.Counter(j['camera']for j in jobs)),long_clip_count=len(long),duration_coverage=sum(j['analysis_seconds']is not None for j in jobs),client_duration_coverage=sum(j['client_seconds']is not None for j in jobs),carry_in_accepted=sum(j['carry_in']for j in jobs),post_replay_seconds=stats([j['post_replay_seconds']for j in jobs if j['post_replay_seconds']is not None]),unfinished_at_cutoff=unfinished,long_clips=sorted(long,key=lambda j:j['analysis_seconds'],reverse=True),all_jobs=jobs,hourly=dict(collections.Counter(datetime.fromtimestamp(j['accepted_at'],CST).strftime('%Y-%m-%d %H:00')for j in jobs)),warning_lines=[line for line in slotlines if ' WARNING 'in line],error_lines=[line for line in slotlines if ' ERROR 'in line])
now['per_camera']={cam:dict(accepted=len(jj),long_clips=sum(j['analysis_seconds']>=600 for j in jj if j['analysis_seconds']is not None),analysis_seconds=stats([j['analysis_seconds']for j in jj if j['analysis_seconds']is not None]),pre_commit_seconds=stats([j['pre_commit_dell_and_transfer_seconds']for j in jj if j['pre_commit_dell_and_transfer_seconds']is not None]),gate_wait_seconds=stats([j['gate_wait_seconds']for j in jj if j['gate_wait_seconds']is not None]),pi_service_seconds=stats([j['pi_service_seconds']for j in jj if j['pi_service_seconds']is not None]),post_replay_seconds=stats([j['post_replay_seconds']for j in jj if j['post_replay_seconds']is not None]))for cam in now['camera_mix']for jj in[[j for j in jobs if j['camera']==cam]]}
ledger={r['token']for r in rows(P/'accepted-observations.jsonl')if lo<=r['accepted_at']<hi};assert ledger=={r['token']for r in accepted};assert{r['token']for r in accepted}=={r['token']for r in post['accepted_metadata']};assert not any(j['replay_errors']for j in jobs)
out=dict(version='1.0.0',date_updated='2026-12-10',baseline=base,overnight=now,postflight={k:v for k,v in post.items()if k!='accepted_metadata'},dell=read(P/'dell-health.json'),audit_cleanup=read(P/'audit-cleanup.json'),journal_coverage=read(P/'journal-coverage.json'),complete=read(P/'complete.json'),evidence_sha256={('private-audit-'+str(i)if '/cache-audit/'in '/'+n else n):h for i,(n,h)in enumerate(read(P/'evidence-manifest.json')['files'].items())});(P/'analysis.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in now.items()if k not in('all_jobs','long_clips','warning_lines','error_lines','api')},indent=2))
