"""BlinkDRS controlled-session recorder 1.2.0, 2026-12-03."""
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import collections,hashlib,importlib.util,json,math,signal,sqlite3,statistics,subprocess,time,traceback
VERSION='1.2.0';UPDATED='2026-12-03';OWNER='PI-fallback-slot-1'
WORKER_SHA='e1be7d893176e0debcaf0c013081b3233bc3e9ed960a88e94e19ec53b1a8f9e0'
SUPERVISOR_SHA='9291d9ffc7d6d19641aa4d452b4bcfc53d7e64a83371b02b1b51b0c74bca64aa'
p=Path(__file__).resolve().parent;r=Path('/home/dan/BlinkDRS-Controller');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper');ending=False
UNITS=('blink-pi-standby.service','blink-dvr.service','blink-identity.service')
def atomic(name,value):
 q=p/name;t=q.with_suffix(q.suffix+'.partial');t.write_text(json.dumps(value,indent=2));t.replace(q)
def append(name,value):
 with(p/name).open('a')as f:f.write(json.dumps(value)+'\n')
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def load(file,name):
 spec=importlib.util.spec_from_file_location(name,file);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def advance_gate(gate,metadata,now,present):
 if present is False:
  if gate.get('offline_start')is None:gate['offline_start']=now
  if now-gate['offline_start']>=3600:gate['long_offline']=True
  gate['return_start']=None;metadata.pop('pc_return_first_seen',None)
 elif present is True:
  if gate.get('long_offline'):
   if gate.get('return_start')is None:gate['return_start']=now;metadata['pc_return_first_seen']=now
   if now-gate['return_start']>=300:return 'PC helper presence returned for five minutes after at least one hour offline'
  gate['offline_start']=None
 else:
  gate['offline_start']=None;gate['return_start']=None;metadata.pop('pc_return_first_seen',None)
 return None
def exposure(samples):
 windows=[];unknown=0
 for prev,row in zip(samples,samples[1:]):
  seconds=row['utc']-prev['utc']
  if seconds>90 or seconds<=0 or prev.get('pc_present')is None or row.get('pc_present')is None:
   unknown+=max(0,seconds);continue
  if prev['pc_present']is False and row['pc_present']is False:
   if windows and windows[-1]['end']==prev['utc']:windows[-1]['end']=row['utc']
   else:windows.append(dict(start=prev['utc'],end=row['utc']))
 return windows,unknown
def metrics(rows):
 values=sorted(v['seconds']for v in rows)
 return dict(requests=len(rows),errors=sum(bool(v['error'])for v in rows),median_seconds=statistics.median(values)if values else None,p95_seconds=values[max(0,math.ceil(.95*len(values))-1)]if values else None,max_seconds=max(values,default=None),over_two_seconds=sum(v>2 for v in values))
def classify(attempts,entries,guards,samples):
 journal=[e for e in entries if e.get('unit',UNITS[0])==UNITS[0]]
 launches=sorted((e['at'],str(e['pid']))for e in journal if'INFO Pi standby'in e['message']and'one slot'in e['message'])
 memory={str(g['worker_pid'])for g in guards if g.get('worker_pid')and g.get('reason')=='memory pressure'}
 explicit_pc={str(e['pid'])for e in journal if'yielded to PC'in e['message']}
 errors={str(e['pid'])for e in journal if'ERROR Pi standby deferred'in e['message']}
 result=[]
 for attempt in attempts.values():
  v=dict(attempt);at=v['first_seen_utc'];pid=next((pid for start,pid in reversed(launches)if start<=at),None)
  v['worker_pid']=pid;terminal=v.get('terminal_seen_utc');status=v['status']
  evidence=[e for e in journal if str(e['pid'])==pid]
  stops=[e['at']for e in evidence if'LostLease:'in e['message']or'ERROR Pi standby deferred'in e['message']or'yielded to PC'in e['message']]
  stop=max(stops,default=terminal or 0)
  # Generic LostLease is NOT return evidence. Require independently observed
  # PC presence near the interruption AND the same active worker in guard data.
  pc_near=any(s.get('pc_present')is True and abs(s['utc']-stop)<=60 for s in samples)if stop else False
  active_near=any(str(g.get('worker_pid'))==pid and 0<=stop-g['utc']<=90 for g in guards)if stop else False
  supported_pc=pid in explicit_pc or(pc_near and active_near and bool(stops))
  if status=='accepted':kind='completed'
  elif status=='leased'and not v.get('expired'):kind='in_progress'
  elif pid in memory:kind='memory_guard_abort'
  elif supported_pc:kind='supported_pc_return_interruption'
  elif pid in errors:kind='analysis_error'
  else:kind='unattributed_abort'
  v['classification']=kind
  v['reasons']=list(dict.fromkeys(e['message']for e in evidence if any(t in e['message']for t in('Error:','IncompleteAnimalAnalysis:','LostLease:','budget reached','yielded to PC'))))
  if kind=='supported_pc_return_interruption':v['return_evidence']='explicit return or PC-presence/active-worker correlation within sampling uncertainty'
  result.append(v)
 matched={v['worker_pid']for v in result}
 unmatched=[dict(pid=pid,reasons=[e['message']for e in journal if str(e['pid'])==pid])for pid in sorted(errors-matched)]
 return result,unmatched
def summarize(samples,http,entries,accepted,attempts,guards,metadata,reason=None):
 windows,unknown=exposure(samples);seconds=sum(w['end']-w['start']for w in windows)
 offline=[v for v in accepted if any(w['start']<=v['accepted_at']<=w['end']for w in windows)]
 offline_http=[v for v in http if v.get('pc_present')is False]
 classified,unmatched=classify(attempts,entries,guards,samples);counts=dict(collections.Counter(v['classification']for v in classified))
 launches=[e['at']for e in entries if e.get('unit',UNITS[0])==UNITS[0]and'INFO Pi standby'in e['message']and'one slot'in e['message']]
 start=min(launches,default=None);end=metadata.get('pc_return_first_seen')or(samples[-1]['utc']if samples else metadata['started_utc'])
 hours=(end-start)/3600 if start is not None and end>start else None
 matched=[v for v in accepted if start is not None and start<=v['accepted_at']<=end];rate=len(matched)/hours if hours else None
 busy=lambda e:any(t in e['message'].lower()for t in('database busy','database is busy','database is locked','sqlite_busy'))
 by_unit={u:sum(busy(e)for e in entries if e.get('unit')==u)for u in UNITS}
 baselines=json.loads((p/'baselines.json').read_text());comparisons=[]
 for b in baselines:
  comparisons.append(dict(baseline=b,completed_clip_delta=len(matched)-b['accepted']if start is not None else None,worker_window_rate_change_percent=100*(rate/b['clips_per_hour']-1)if rate is not None else None))
 failures=[v for v in classified if v['classification']in('memory_guard_abort','analysis_error','unattributed_abort')]
 alerts=[]
 if failures or unmatched:alerts.append('Unfinished analyses/worker errors recorded; use lease counts and attributed causes, not LostLease alone')
 if any(v['error']or v['seconds']>2 for v in offline_http):alerts.append('Offline controller request failed or exceeded two seconds')
 if any(s.get('settings_ok')is False for s in samples):alerts.append('Runtime pins/settings changed; do not treat the run as an unchanged one-thread comparison')
 if unknown:alerts.append('Unknown/gapped intervals are excluded from offline exposure')
 if metadata.get('final_journal_error')or any('journal_error'in s for s in samples):alerts.append('Journal coverage incomplete; warning/error counts may be lower bounds')
 out=dict(version=VERSION,date_updated=UPDATED,state='complete'if reason else'measuring_pc_absent'if samples and samples[-1].get('pc_present')is False else'waiting_for_pc_offline',stop_reason=reason,updated_utc=time.time(),metadata=metadata,baseline_comparisons=comparisons,offline_hours=seconds/3600,offline_intervals=windows,offline_completed=len(offline),offline_unique_clips=len({v['catalog_id']for v in offline}),offline_clips_per_hour=len(offline)/(seconds/3600)if seconds else None,matching_worker_window=dict(start=start,end=end,hours=hours,accepted=len(matched),clips_per_hour=rate,provisional=reason is None),accepted_clips=accepted,attempts=classified,attempt_classification_counts=counts,analysis_failures=len(failures),unfinished_attempts_total=sum(v['classification']not in('completed','in_progress')for v in classified),supported_pc_return_interruptions=counts.get('supported_pc_return_interruption',0),unmatched_worker_errors=unmatched,memory_guard_worker_pids=sorted({str(g['worker_pid'])for g in guards if g.get('worker_pid')and g.get('reason')=='memory pressure'}),database_busy_warnings=by_unit[UNITS[0]],database_busy_warnings_all_units=sum(by_unit.values()),database_busy_by_unit=by_unit,controller_pc_absent=metrics(offline_http),controller_all=metrics(http),by_endpoint={e:metrics([v for v in offline_http if v['endpoint']==e])for e in sorted({v['endpoint']for v in offline_http})},unobserved_seconds=unknown,alerts=alerts)
 out['operating_conditions']=dict(peak_temperature_c=max((s.get('temperature_c',0)for s in samples),default=None),minimum_available_mib=min((s['available_mib']for s in samples if'available_mib'in s),default=None),peak_sampled_worker_tree_mib=max((g.get('worker_rss_bytes',0)/1024**2 for g in guards),default=0),throttling_values=sorted({s['throttling']for s in samples if'throttling'in s}),liveview_active_samples=sum(s.get('liveview_active')is True for s in samples),recording_active_samples=sum(s.get('recording_state')not in(None,'idle','saved')for s in samples),settings_unchanged=all(s.get('settings_ok')is True for s in samples),catalog_read_errors=sum('catalog_error'in s for s in samples),journal_read_errors=sum('journal_error'in s for s in samples),minimum_queued_jobs=min((s['queue'].get('queued',0)for s in samples if'queue'in s and s.get('pc_present')is False),default=None))
 out['limitations']=['PC absence uses the unchanged helper lease/recent-acceptance grace rule, not a physical power sensor.','Offline exposure counts only contiguous observed false/false intervals; gaps and unknown samples are excluded. Worker-window rates match the historical method separately.','Failure totals include every terminal nonaccepted lease except separately supported PC-return interruptions. Generic LostLease never establishes a normal return.','Return attribution has sampling uncertainty; raw leases, journal and two-second guard observations are retained for audit.','Memory guard status is polled every two seconds, RSS recorded every ten seconds; briefer peaks/events can still be missed.','Historical first-night failure coverage is explicit errors only; full unfinished-lease totals are unavailable. Its continuous controller-latency baseline is also unavailable.','Compare rates as observed workloads: clip mix, queue availability, active cameras and network/cloud conditions may differ.','DB-warning comparisons use standby-unit scope; all three service scopes are additionally reported.','This collector never claims/requeues clips, changes production settings, starts/stops cameras, or alters recognition, recordings or human confirmations.']
 atomic('comparison.json',out)
 text=[f"Pi controlled session {VERSION}: {out['state']}",'',f"Tonight: {len(matched)} completed / {hours or 0:.3f} worker-window hours; rate {rate}; unfinished analyses {len(failures)}; supported return interruptions {out['supported_pc_return_interruptions']}; standby DB warnings {out['database_busy_warnings']}.",f"Sampled PC-offline exposure: {out['offline_hours']:.3f} hours; completions {len(offline)}; rate {out['offline_clips_per_hour']}.",f"Offline controller: {out['controller_pc_absent']}"]
 for v in comparisons:text.append(f"Baseline {v['baseline']['night']}: {v['baseline']['accepted']} clips / {v['baseline']['hours']:.4f}h = {v['baseline']['clips_per_hour']:.4f}/h; failures {v['baseline']['analysis_failures']} ({v['baseline']['failure_measure']}); busy {v['baseline']['database_busy_warnings']}; rate change {v['worker_window_rate_change_percent']}%.")
 text+=['',f"Stop: {reason or 'collecting'}",*alerts,'',*out['limitations']];(p/'comparison.txt').write_text('\n'.join(text)+'\n');return out
def main():
 global ending
 for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,lambda *_:globals().__setitem__('ending',True))
 assert not(p/'monitor-start.json').exists(),'Existing run must never be overwritten'
 cfg=json.loads((h/'config.json').read_text());db=Path(cfg['db']);worker=load(r/'pi_fallback_worker.py','worker');supervisor=load(r/'pi_standby_supervisor.py','supervisor')
 assert worker.VERSION=='1.0.2'and sha(r/'pi_fallback_worker.py')==WORKER_SHA and sha(r/'pi_standby_supervisor.py')==SUPERVISOR_SHA
 assert len(cfg['source_sha256'])==171 and all(sha(r/n)==v for n,v in cfg['source_sha256'].items())
 assert cfg['source_sha256']==json.loads((r/'.pi-standby-policy.json').read_text())['source_sha256']
 expected={r/n:v for n,v in cfg['source_sha256'].items()};expected.update({q:sha(q)for q in(r/'pi_fallback_worker.py',r/'pi_standby_supervisor.py',r/'.pi-standby-policy.json',h/'config.json')})
 def settings():return all(sha(q)==v for q,v in expected.items())and subprocess.check_output(['systemctl','show',UNITS[0],'-p','CPUQuotaPerSecUSec','--value'],text=True).strip()=='1s'
 assert settings();assert not(h/'claims-paused').exists()
 started=time.time()
 with closing(worker.connection(db))as c:
  initial=c.execute('select coalesce(max(rowid),0)from pc_helper_leases').fetchone()[0]
  assert worker.pc_present(c,started),'Arm this run while the PC helper is present'
 metadata=dict(started_utc=started,deadline_utc=started+5*3600,session='2026-12-03 three-hour PC-helper pause; Windows online',planned_pc_pause_hours=3,production_threads='1/1/1',cpu_quota='100%',rss_guard_mib=1536,source_pins=171,worker_version=worker.VERSION,controller_version='1.2.135',helper_version='1.0.63',worker_sha=WORKER_SHA,guard_poll_seconds=2,rss_record_seconds=10,sample_seconds=30,stop_after_stable_pc_return_seconds=300,minimum_offline_seconds=3600,initial_lease_rowid=initial,remote_directory=str(p),configuration_fingerprints={str(k):v for k,v in expected.items()})
 atomic('monitor-start.json',metadata)
 samples=[];http=[];entries=[];accepted=[];attempts={};guards=[];gate={};cursor=None;last_settings=0;last_journal=0;last_main=0;last_guard_write=0;last_pid=None;last_status=None;settings_ok=True;reason=None
 def read_journal():
  nonlocal cursor,last_journal
  cmd=['journalctl',*[x for unit in UNITS for x in('-u',unit)],'-o','json','--no-pager']+(['--after-cursor',cursor]if cursor else['--since','@'+str(int(started))])
  for line in subprocess.check_output(cmd,text=True,timeout=15).splitlines():
   j=json.loads(line);cursor=j['__CURSOR'];v=dict(at=int(j['__REALTIME_TIMESTAMP'])/1e6,pid=str(j.get('_PID','')),unit=j.get('_SYSTEMD_UNIT',''),message=j.get('MESSAGE',''))
   if v['at']>=started:entries.append(v);append('journal.jsonl',v)
  last_journal=time.time();atomic('journal-cursor.json',dict(cursor=cursor))
 while not ending and time.time()<metadata['deadline_utc']:
  began=time.monotonic();now=time.time()
  try:
   s=json.loads((h/'pi-fallback/supervisor-status.json').read_text());state=s.get('state');last_pid=s.get('worker_pid')or(last_pid if state=='deferred'else None)
   g=dict(utc=now,state=state,worker_pid=last_pid,reason=s.get('reason'),status_updated_at=s.get('updated_at'))
   if last_pid:
    ok,available,rss=supervisor.memory_budget(int(last_pid));g.update(worker_rss_bytes=rss,available_bytes=available,memory_budget_ok=ok)
   if now-last_guard_write>=10 or(s.get('reason'),last_pid,state)!=last_status:
    guards.append(g);append('guard-samples.jsonl',g);last_guard_write=now;last_status=(s.get('reason'),last_pid,state)
  except Exception as exc:append('guard-errors.jsonl',dict(utc=now,error=repr(exc)))
  if now-last_main>=30:
   row=dict(utc=now,pc_present=None)
   try:
    with closing(worker.connection(db))as c:
     row['pc_present']=worker.pc_present(c,now)
     leases=c.execute('select rowid,catalog_id,owner,status,expires,accepted_at from pc_helper_leases where rowid>?and owner=?order by rowid',(initial,OWNER)).fetchall()
     for lease in leases:
      key=str(lease['rowid']);old=attempts.get(key);v=dict(lease);v['first_seen_utc']=old['first_seen_utc']if old else now;v['last_seen_utc']=now;v['status_history']=list(old['status_history'])if old else[]
      if not old or old['status']!=v['status']:v['status_history'].append(dict(utc=now,status=v['status']))
      v['expired']=v['status']=='leased'and v['expires']<now
      if v['status']!='leased'or v['expired']:v['terminal_seen_utc']=old.get('terminal_seen_utc',now)if old else now
      attempts[key]=v
     accepted=[dict(v)for v in c.execute("select rowid,catalog_id,accepted_at from pc_helper_leases where status='accepted'and accepted_at>=?and owner=?order by accepted_at",(started,OWNER))]
     row['queue']={v[0]:v[1]for v in c.execute('select state,count(*)from identity_analysis_jobs group by state')}
    atomic('attempts.json',list(attempts.values()))
   except Exception as exc:row['catalog_error']=repr(exc);row['pc_present']=None
   if now-last_settings>=300:
    try:settings_ok=settings()
    except Exception:settings_ok=False
    last_settings=now
   row['settings_ok']=settings_ok
   for endpoint in('health','liveview/status','liveview/recording')+(('clips?limit=10',)if len(samples)%4==0 else()):
    t=time.perf_counter();error=None;data=None
    try:
     with urlopen('http://127.0.0.1:8000/api/v1/'+endpoint,timeout=3)as response:data=json.load(response)
     if endpoint=='health'and data.get('status')!='ok':raise RuntimeError('Health not ok')
    except Exception as exc:error=repr(exc)
    v=dict(utc=time.time(),endpoint=endpoint,seconds=time.perf_counter()-t,error=error,pc_present=row['pc_present']);http.append(v);append('http-samples.jsonl',v)
    if data is not None:
     if endpoint=='liveview/status':row['liveview_active']=data['active']
     elif endpoint=='liveview/recording':row['recording_state']=data['state']
     elif endpoint=='health':row['network']={k:data.get(k)for k in('internet_reachable','blink_cloud_reachable','last_poll_error')}
   row['temperature_c']=int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000
   row['available_mib']=next(int(l.split()[1])for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:'))/1024
   row['throttling']=subprocess.check_output(['vcgencmd','get_throttled'],text=True,timeout=3).strip()
   if now-last_journal>=60:
    try:read_journal()
    except Exception as exc:row['journal_error']=repr(exc)
   reason=advance_gate(gate,metadata,now,row['pc_present']);samples.append(row);append('samples.jsonl',row);summarize(samples,http,entries,accepted,attempts,guards,metadata,reason);last_main=now
   if reason:break
  until=began+2
  while not ending and time.monotonic()<until:time.sleep(min(.5,until-time.monotonic()))
 if not reason:reason='collector stopped'if ending else'five-hour bounded session deadline reached'
 try:read_journal()
 except Exception as exc:metadata['final_journal_error']=repr(exc)
 summarize(samples,http,entries,accepted,attempts,guards,metadata,reason)
if __name__=='__main__':
 try:main()
 except BaseException as exc:atomic('monitor-error.json',dict(error=repr(exc),traceback=traceback.format_exc(),utc=time.time()));raise
