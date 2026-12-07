"""BlinkDRS bounded overnight recorder 1.0.1 (2026-12-01), read-only production access."""
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import collections,hashlib,importlib.util,json,math,signal,sqlite3,statistics,subprocess,time,traceback
VERSION='1.0.1';UPDATED='2026-12-01'
p=Path(__file__).resolve().parent;r=Path('/home/dan/BlinkDRS-Controller');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper')
OWNER='PI-fallback-slot-1';ending=False
def atomic(name,value):
 q=p/name;t=q.with_suffix(q.suffix+'.partial');t.write_text(json.dumps(value,indent=2));t.replace(q)
def append(name,value):
 with(p/name).open('a')as f:f.write(json.dumps(value)+'\n')
def load(file,name):
 s=importlib.util.spec_from_file_location(name,file);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def percentile(values,pct):return sorted(values)[max(0,math.ceil(pct*len(values))-1)]if values else None
def advance_gate(gate,metadata,now,present):
 if present is False:
  if gate.get('offline_start')is None:gate['offline_start']=now
  if now-gate['offline_start']>=3600:gate['long_offline']=True
  gate['return_start']=None;metadata.pop('pc_return_first_seen',None)
 elif present is True:
  if gate.get('long_offline'):
   if gate.get('return_start')is None:gate['return_start']=now;metadata['pc_return_first_seen']=now
   if now-gate['return_start']>=300:return 'PC helper presence returned for five minutes after an overnight absence'
  gate['offline_start']=None
 else:
  gate['offline_start']=None;gate['return_start']=None;metadata.pop('pc_return_first_seen',None)
 return None
def failures(entries):
 errors={j['pid']for j in entries if'ERROR Pi standby deferred'in j['message']}
 interrupted={j['pid']for j in entries if'LostLease:'in j['message']or'yielded to PC'in j['message']}
 result=[]
 for pid in sorted(errors-interrupted):
  reasons=list(dict.fromkeys(j['message']for j in entries if j['pid']==pid and('IncompleteAnimalAnalysis:'in j['message']or'budget reached'in j['message']or'Error:'in j['message'])))
  result.append(dict(pid=pid,reasons=reasons))
 return result,sorted(interrupted)
def summarize(samples,http,entries,accepted,attempts,metadata,reason=None):
 windows=[];start=None;offline_seconds=0;unobserved_seconds=0
 for i,row in enumerate(samples):
  valid=row.get('pc_present')is not None
  if valid and not row['pc_present']and start is None:start=row['utc']
  if start is not None and(not valid or row.get('pc_present')):
   windows.append(dict(start=start,end=row['utc']));start=None
  if i:
   prev=samples[i-1];seconds=row['utc']-prev['utc']
   if seconds>90 or not valid or prev.get('pc_present')is None:unobserved_seconds+=seconds
   elif not prev['pc_present']and not row['pc_present']:offline_seconds+=seconds
 if start is not None:windows.append(dict(start=start,end=samples[-1]['utc'],ongoing=True))
 offline_http=[x for x in http if x.get('pc_present')is False]
 def metrics(rows):
  vals=[x['seconds']for x in rows];return dict(requests=len(rows),errors=sum(bool(x['error'])for x in rows),median_seconds=statistics.median(vals)if vals else None,p95_seconds=percentile(vals,.95),max_seconds=max(vals,default=None),over_two_seconds=sum(v>2 for v in vals))
 analysis_failures,interruptions=failures(entries)
 launches={j['pid']:j['at']for j in entries if'INFO Pi standby'in j['message']and'one slot'in j['message']}
 successful=[]
 for j in entries:
  if'Accepted standby clip 'in j['message']and j['pid']in launches:
   successful.append(dict(catalog_id=int(j['message'].rsplit(' ',1)[-1]),seconds=j['at']-launches[j['pid']],pid=j['pid']))
 first_launch=min(launches.values(),default=None)
 matching_end=metadata.get('pc_return_first_seen')or(samples[-1]['utc']if samples else metadata['started_utc'])
 matching_hours=(matching_end-first_launch)/3600 if first_launch and matching_end>first_launch else None
 matched=[v for v in accepted if first_launch and first_launch<=v['accepted_at']<=matching_end]
 baseline=json.loads((p/'baseline.json').read_text());rate=len(matched)/matching_hours if matching_hours else None
 offline_accepted=[v for v in accepted if any(w['start']<=v['accepted_at']<=w['end']for w in windows)]
 alerts=[]
 if analysis_failures:alerts.append('Analysis failures recorded; see per-worker reasons')
 if any(x['error']or x['seconds']>2 for x in offline_http):alerts.append('Offline controller requests failed or exceeded two seconds')
 if any(row.get('settings_ok')is False for row in samples):alerts.append('Source/config/CPU quota changed during measurement')
 if unobserved_seconds>90:alerts.append('Monitoring gaps or unknown PC-presence samples; exclude these from offline exposure')
 out=dict(version=VERSION,date_updated=UPDATED,state='complete'if reason else('measuring_pc_absent'if samples and samples[-1].get('pc_present')is False else'waiting_for_pc_offline'),stop_reason=reason,updated_utc=time.time(),metadata=metadata,baseline=baseline,offline_hours=offline_seconds/3600,offline_intervals=windows,offline_accepted=len(offline_accepted),offline_unique_clips=len({v['catalog_id']for v in offline_accepted}),offline_clips_per_hour=len(offline_accepted)/(offline_seconds/3600)if offline_seconds else None,matching_worker_window=dict(start=first_launch,end=matching_end,hours=matching_hours,accepted=len(matched),clips_per_hour=rate,percent_change_vs_prior=100*(rate/baseline['clips_per_hour']-1)if rate is not None else None,provisional=not bool(reason)),accepted_clips=accepted,attempts=list(attempts.values()),analysis_failures=analysis_failures,interrupted_worker_pids=interruptions,database_busy_warnings=sum('database busy'in j['message']for j in entries),completed_clip_wall_seconds=successful,controller_all=metrics(http),controller_pc_absent=metrics(offline_http),by_endpoint={e:metrics([x for x in offline_http if x['endpoint']==e])for e in sorted({x['endpoint']for x in offline_http})},unobserved_seconds=unobserved_seconds,alerts=alerts,limitations=['PC absent means no active/recent non-Pi helper according to the unchanged production grace rule; it is not a physical power sensor.','Thirty-second samples give interval boundaries about thirty seconds of uncertainty, plus any explicitly reported monitoring gaps.','Prior-night window was reconstructed from worker launch/interruption logs; both exposure-based and matching worker-window rates are shown.','Different clip contents, queue availability, network/cloud interruptions and active camera use can affect throughput.','No prior-night continuous HTTP latency series exists; do not invent a before/after latency percentage.','This recorder never claims/requeues jobs, edits catalog rows, changes thread settings, or starts/stops camera sessions.'])
 out['operating_conditions']=dict(peak_temperature_c=max((s.get('temperature_c',0)for s in samples),default=None),minimum_available_mib=min((s['available_mib']for s in samples if'available_mib'in s),default=None),throttling_values=sorted({s['throttling']for s in samples if'throttling'in s}),liveview_active_samples=sum(s.get('liveview_active')is True for s in samples),recording_active_samples=sum(s.get('recording_state')not in(None,'idle','saved')for s in samples),network_unreachable_samples=sum(s.get('network',{}).get('internet_reachable')is False for s in samples),settings_unchanged=all(s.get('settings_ok')is True for s in samples),catalog_read_errors=sum('catalog_error'in s for s in samples),journal_read_errors=sum('journal_error'in s for s in samples))
 if out['operating_conditions']['journal_read_errors']:out['alerts'].append('Journal-read errors recorded; check coverage before counting failures')
 atomic('comparison.json',out)
 text=[f"Pi overnight comparison: {out['state']}",f"Prior: {baseline['accepted']} clips / {baseline['hours']:.2f} worker-window hours = {baseline['clips_per_hour']:.3f}/hour; {baseline['analysis_failed_attempts']} failures; {baseline['database_busy_warnings']} DB busy warnings.",f"Tonight: {len(offline_accepted)} accepted during {offline_seconds/3600:.3f} sampled offline hours; {len(analysis_failures)} analysis failures; {out['database_busy_warnings']} DB busy warnings.",f"Offline controller: {out['controller_pc_absent']}",f"Matching worker-window comparison: {out['matching_worker_window']}",f"Stop reason: {reason or 'still collecting'}",'\n'.join(out['limitations'])]
 (p/'comparison.txt').write_text('\n'.join(text)+'\n');return out
def main():
 global ending
 for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,lambda *_:globals().__setitem__('ending',True))
 assert not(p/'monitor-start.json').exists(),'This run already started; preserve it rather than overwrite'
 cfg=json.loads((h/'config.json').read_text());db=Path(cfg['db'])
 worker=load(r/'pi_fallback_worker.py','worker')
 assert worker.VERSION=='1.0.1'and sha(r/'pi_fallback_worker.py')=='b59929e82e80a9552832896329494610be634ebed87a60e7a22efd82c8524f84'
 expected={r/'pi_fallback_worker.py':sha(r/'pi_fallback_worker.py'),r/'pi_standby_supervisor.py':sha(r/'pi_standby_supervisor.py'),r/'.pi-standby-policy.json':sha(r/'.pi-standby-policy.json'),h/'config.json':sha(h/'config.json')}
 assert all(sha(r/n)==v for n,v in cfg['source_sha256'].items())
 assert subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','CPUQuotaPerSecUSec','--value'],text=True).strip()=='1s'
 started=time.time();metadata=dict(started_utc=started,deadline_utc=started+30*3600,production_threads='1/1/1',cpu_quota='100%',sample_seconds=30,one_overnight_cycle=True,stop_after_pc_returns_stably_seconds=300,minimum_offline_interval_seconds=3600,paired_source_pins=170,worker_version=worker.VERSION,remote_directory=str(p))
 with closing(worker.connection(db))as c:last_id=c.execute('select coalesce(max(rowid),0)from pc_helper_leases').fetchone()[0]
 metadata['initial_lease_rowid']=last_id
 journal=subprocess.check_output(['journalctl','-u','blink-pi-standby.service','-n','1','-o','json','--no-pager'],text=True)
 cursor=json.loads(journal.splitlines()[-1])['__CURSOR']if journal.strip()else None
 atomic('monitor-start.json',metadata)
 samples=[];http=[];entries=[];accepted=[];attempts={};last_journal=0;last_settings=0;settings_ok=True;gate={};reason=None
 while not ending and time.time()<metadata['deadline_utc']:
  began=time.monotonic();now=time.time();row=dict(utc=now,pc_present=None)
  try:
   with closing(worker.connection(db))as c:
    row['pc_present']=worker.pc_present(c,now)
    new=c.execute('select rowid,catalog_id,owner,status,expires from pc_helper_leases where rowid>?order by rowid',(last_id,)).fetchall()
    for lease in new:
     last_id=max(last_id,lease['rowid'])
     if lease['owner']==OWNER:attempts[str(lease['rowid'])]=dict(lease)
    for key in list(attempts):
     value=c.execute('select rowid,catalog_id,owner,status,expires from pc_helper_leases where rowid=?',(int(key),)).fetchone()
     if value:attempts[key]=dict(value)
    accepted=[dict(v)for v in c.execute("select rowid,catalog_id,accepted_at from pc_helper_leases where status='accepted'and accepted_at>=?and owner=?order by accepted_at",(started,OWNER))]
    row['queue']={v[0]:v[1]for v in c.execute('select state,count(*)from identity_analysis_jobs group by state')}
   for name in('supervisor-status.json','status.json'):
    file=h/'pi-fallback'/name
    if file.exists():row[name]=json.loads(file.read_text())
  except Exception as e:row['catalog_error']=repr(e)
  if now-last_settings>=300:
   try:settings_ok=all(sha(q)==v for q,v in expected.items())and subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','CPUQuotaPerSecUSec','--value'],text=True).strip()=='1s'
   except Exception:settings_ok=False
   last_settings=now
  row['settings_ok']=settings_ok
  for endpoint in('health','liveview/status','liveview/recording')+ (('clips?limit=10',)if len(samples)%4==0 else()):
   t=time.perf_counter();error=None;data=None
   try:
    with urlopen('http://127.0.0.1:8000/api/v1/'+endpoint,timeout=3)as response:data=json.load(response)
    if endpoint=='health'and data.get('status')!='ok':raise RuntimeError('Health not ok')
   except Exception as e:error=repr(e)
   event=dict(utc=time.time(),endpoint=endpoint,seconds=time.perf_counter()-t,error=error,pc_present=row['pc_present']);http.append(event);append('http-samples.jsonl',event)
   if data is not None:
    if endpoint=='liveview/status':row['liveview_active']=data['active']
    elif endpoint=='liveview/recording':row['recording_state']=data['state']
    elif endpoint=='health':row['network']=dict(internet_reachable=data.get('internet_reachable'),blink_cloud_reachable=data.get('blink_cloud_reachable'),last_poll_error=data.get('last_poll_error'))
  row['temperature_c']=int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000
  row['available_mib']=next(int(l.split()[1])for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:'))/1024
  row['throttling']=subprocess.check_output(['vcgencmd','get_throttled'],text=True).strip()
  if now-last_journal>=120 or ending:
   try:
    command=['journalctl','-u','blink-pi-standby.service','-o','json','--no-pager']+(['--after-cursor',cursor]if cursor else['--since','@'+str(int(started))])
    raw=subprocess.check_output(command,text=True,timeout=15)
    for line in raw.splitlines():
     j=json.loads(line);cursor=j['__CURSOR'];value=dict(at=int(j['__REALTIME_TIMESTAMP'])/1e6,pid=j.get('_PID',''),message=j.get('MESSAGE',''))
     if value['at']>=started:entries.append(value);append('journal.jsonl',value)
    last_journal=now;atomic('journal-cursor.json',dict(cursor=cursor))
   except Exception as e:row['journal_error']=repr(e)
  reason=advance_gate(gate,metadata,now,row['pc_present'])
  samples.append(row);append('samples.jsonl',row);summarize(samples,http,entries,accepted,attempts,metadata,reason)
  if reason:break
  until=began+30
  while not ending and time.monotonic()<until:time.sleep(min(1,until-time.monotonic()))
 if not reason:reason='collector stopped'if ending else'thirty-hour bounded collection deadline reached'
 # Drain the journal cursor once more so the final report includes the tail.
 try:
  command=['journalctl','-u','blink-pi-standby.service','-o','json','--no-pager']+(['--after-cursor',cursor]if cursor else['--since','@'+str(int(started))])
  for line in subprocess.check_output(command,text=True,timeout=15).splitlines():
   j=json.loads(line);value=dict(at=int(j['__REALTIME_TIMESTAMP'])/1e6,pid=j.get('_PID',''),message=j.get('MESSAGE',''))
   if value['at']>=started:entries.append(value);append('journal.jsonl',value)
 except Exception as e:metadata['final_journal_error']=repr(e)
 summarize(samples,http,entries,accepted,attempts,metadata,reason)
if __name__=='__main__':
 try:main()
 except BaseException as exc:atomic('monitor-error.json',dict(error=repr(exc),traceback=traceback.format_exc(),utc=time.time()));raise
