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
lo=1796781600.;hi=lo+11*3600;cut=read(OLD/'cutoff-snapshot.json');accepted=[r for r in cut['accepted']if lo<=r['accepted_at']<hi and r['owner'].startswith('DRS01_SVR-slot-')];samples=[r for r in rows(OLD/'samples.jsonl')if lo<=r['utc']<hi];rpcall=rows(OLD/'dell/data/rpc-events.jsonl');rpc=[r for r in rpcall if lo<=r['utc']<hi];jobs=job_details(accepted,rpcall,OLD/'dell',lo,hi);long=[j for j in jobs if j['analysis_seconds']is not None and j['analysis_seconds']>=600];journal=[r for r in rows(OLD/'overnight-journal.jsonl')if lo<=int(r['__REALTIME_TIMESTAMP'])/1e6<hi]
procs=[p for s in samples for p in s['processes']if p['environment'].get('BLINK_ROUTE_SOURCE_IO_SECONDS')=='120'];bad=read(OLD/'analysis.json');failed=[r for r in cut['failed_jobs']if lo<=datetime.strptime(r['updated_at'],'%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc).timestamp()<hi];api={ep:dict(latency_seconds=stats([r['api'][ep]['seconds']for r in samples if ep in r['api']and r['api'][ep]['ok']]),failures=sum(ep in r['api']and not r['api'][ep]['ok']for r in samples))for ep in('health','clips?limit=20','liveview/status','liveview/recording')}
baseline=dict(window_start_local=datetime.fromtimestamp(lo,CST).isoformat(),window_end_local=datetime.fromtimestamp(hi,CST).isoformat(),hours=11,accepted=len(accepted),unique_accepted=len({r['catalog_id']for r in accepted}),accepted_clips_per_hour=len({r['catalog_id']for r in accepted})/11,terminal_failed_jobs=failed,returned_attempts=sum(r['action']=='release'for r in rpc),rpc_errors=dict(collections.Counter(r.get('server_error')or r.get('error')for r in rpc if r.get('server_error')or r.get('error'))),scoring_retries=sum(r.get('scoring_retries',0)or 0 for r in rpc),journal_busy_warnings=sum(bool(BUSY.search(str(r.get('MESSAGE',''))))for r in journal),rpc_busy_warnings=sum(bool(BUSY.search(json.dumps(r)))for r in rpc),kernel_oom_messages=sum(r.get('_audit_source')=='kernel'and any(k in str(r.get('MESSAGE','')).lower()for k in('out of memory','oom-kill','killed process'))for r in journal),sample_count=len(samples),sample_gaps_seconds=stats([b['utc']-a['utc']for a,b in zip(samples,samples[1:])]),host_available_mib=stats([r['available_bytes']/1048576 for r in samples]),validation_observed_kernel_peak_mib=max((int(p['limits'].get('memory.peak','0'))for p in procs),default=0)/1048576,api=api,camera_mix=dict(collections.Counter(j['camera']for j in jobs)),long_clip_count=len(long),duration_coverage=sum(j['analysis_seconds']is not None for j in jobs),long_clips=sorted(long,key=lambda j:j['analysis_seconds'],reverse=True),all_jobs=jobs,cloud_connection_error_records=sum('connection error'in str(r.get('MESSAGE','')).lower()for r in journal),comparison_limits=['Matched wall-clock window is11h, shorter than the previous reported11.28005h morning audit.','The full window includes last night\'s cloud/DNS interruption and idle/arrival differences.','Last night preceded today\'s frame-cache and scoring-preparation changes; an overnight difference cannot isolate one function.','Pre-commit time includes transfers and Dell analysis, not CPU time.','Gate/service durations are recorded RPC observations. Missing or retried RPC timings are incomplete.','Successful bridge stderr is not retained by transport. Busy-warning counts apply only to captured sources.','No per-clip post-replay audit was enabled last night.'])
slot_busy=0
for f in(OLD/'dell').glob('slot-*.log*'):
 for line in f.read_text(encoding='utf-8-sig',errors='replace').splitlines():
  try:t=datetime.strptime(line[:23],'%Y-%m-%d %H:%M:%S,%f').replace(tzinfo=CST).timestamp()
  except ValueError:continue
  if lo<=t<hi and BUSY.search(line):slot_busy+=1
baseline['slot_busy_warnings']=slot_busy
baseline['per_camera']={camera:dict(accepted=len(jj),long_clips=sum(j['analysis_seconds']is not None and j['analysis_seconds']>=600 for j in jj),analysis_seconds=stats([j['analysis_seconds']for j in jj if j['analysis_seconds']is not None]),pre_commit_seconds=stats([j['pre_commit_dell_and_transfer_seconds']for j in jj if j['pre_commit_dell_and_transfer_seconds']is not None]),gate_wait_seconds=stats([j['gate_wait_seconds']for j in jj if j['gate_wait_seconds']is not None]),pi_service_seconds=stats([j['pi_service_seconds']for j in jj if j['pi_service_seconds']is not None]))for camera in sorted({j['camera']for j in jobs})for jj in[[j for j in jobs if j['camera']==camera]]}
baseline['long_clips_pi_queue_plus_service_dominant']=sum(j['pi_service_seconds']is not None and j['gate_wait_seconds']+j['pi_service_seconds']>=j['pre_commit_dell_and_transfer_seconds']for j in long)
baseline['evidence_sha256']={str(f.relative_to(OLD)):hashlib.sha256(f.read_bytes()).hexdigest()for f in[OLD/'cutoff-snapshot.json',OLD/'samples.jsonl',OLD/'dell/data/rpc-events.jsonl',OLD/'overnight-journal.jsonl']}
(P/'baseline-matched.json').write_text(json.dumps(baseline,indent=2))
newrpc=rows(P/'dell-before/rpc-events.jsonl');start=1796852274.9773865;end=meta['captured_utc'];newacc=[r for r in meta['accepted']if start<=r['accepted_at']<end];newjobs=job_details(newacc,newrpc,P/'dell-before',start,end);newlong=[j for j in newjobs if j['analysis_seconds']is not None and j['analysis_seconds']>=600]
result=dict(baseline=baseline,current_fix_window=dict(start=start,end=end,accepted=len(newjobs),duration_coverage=sum(j['analysis_seconds']is not None for j in newjobs),long_clip_count=len(newlong),long_clips=sorted(newlong,key=lambda j:j['analysis_seconds'],reverse=True),all_jobs=newjobs),limitations=baseline['comparison_limits']);(P/'long-clip-investigation.json').write_text(json.dumps(result,indent=2))
for label,jj in [('last_night',long),('after_fix_so_far',newlong)]:
 print(label,dict(long_clips=len(jj),largest_measured_phase=dict(collections.Counter(j['largest_measured_phase']for j in jj)),worst=sorted(jj,key=lambda j:j['analysis_seconds'],reverse=True)[:3]))
print('Matched baseline:',len(accepted),'accepted;',len(accepted)/11,'per hour;',len(failed),'failed;',baseline['validation_observed_kernel_peak_mib'],'MiB peak')
