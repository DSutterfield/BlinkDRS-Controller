from pathlib import Path
import json,statistics,datetime,shutil
p=Path(__file__).resolve().parent;o=p.parent.parent/'outputs'
d=json.loads((p/'result-final.json').read_text());a=json.loads((p/'result-audit.json').read_text());night=json.loads((o/'Pi-overnight-20261203-recorder-raw.json').read_text());recovery=json.loads((p/'recovery-result.json').read_text())
assert d['state']=='complete'and a['passed']and recovery['helper_restart_requested']and recovery['pi_cleanup_ok']
assert d['attempt_classification_counts']=={'completed':6,'supported_pc_return_interruption':1}
es=[json.loads(v)for v in(p/'result-journal.jsonl').read_text().splitlines()]
accepted=[e for e in es if'Accepted standby clip 'in e['message']]
assert {int(e['message'].rsplit(' ',1)[-1])for e in accepted}=={v['catalog_id']for v in d['accepted_clips']}
w=d['matching_worker_window'];nw=night['matching_worker_window'];change=100*(w['clips_per_hour']/nw['clips_per_hour']-1)
rows=[json.loads(v)for v in(p/'result-resources.jsonl').read_text().splitlines()]
rows=[v for v in rows if w['start']<=v['utc']<=w['end']and'cpu_stat'in v];first,last=rows[0],rows[-1]
cpu=(last['cpu_stat']['usage_usec']-first['cpu_stat']['usage_usec'])/1e6/(last['utc']-first['utc'])
tz=datetime.timezone(datetime.timedelta(hours=-6));restart=datetime.datetime.fromtimestamp(recovery['started_utc'],tz).isoformat()
out=dict(title='Three-hour Pi-only performance test while Windows remained online',date='2026-12-03',complete=True,window_central=a['window_central'],pc_helpers_restarted=True,helper_restart_requested_central=restart,pc_current_leases=a['current_pc_leases'],recovery=recovery,comparison=dict(last_night=dict(completed=38,hours=nw['hours'],clips_per_hour=nw['clips_per_hour'],analysis_failures=0,database_busy_warnings=0,controller=night['controller_pc_absent']),three_hour_test=dict(completed=6,hours=w['hours'],clips_per_hour=w['clips_per_hour'],analysis_failures=d['analysis_failures'],database_busy_warnings=d['database_busy_warnings'],controller=d['controller_pc_absent']),clips_per_hour_change_percent=change),pc_return_interruption=dict(count=1,catalog_id=41072,job_state_at_audit=a['final_clip_job']['state'],evidence='Lease retired at observed PC return; generic LostLease checked against independent PC presence, active worker and queued job.'),memory=dict(peak_worker_tree_mib=d['operating_conditions']['peak_sampled_worker_tree_mib'],recorded_memory_guard_stops=len(d['memory_guard_worker_pids']),rss_guard_mib=1536),cpu_observation=dict(mean_core_equivalents=cpu,mean_percent_of_one_core=100*cpu,observed_hours=(last['utc']-first['utc'])/3600,scope='Standby service and descendants; cumulative CPU counters differenced within observed active window'),operating_conditions=d['operating_conditions'],monitoring=dict(unobserved_seconds=d['unobserved_seconds'],alerts=d['alerts']),production_threads='1/1/1',production_cpu_quota='100%',runtime_unchanged=a['source_config_policy_and_pids_unchanged'],audit=a,recorder=d,limitations=['Six completed clips and a shorter window do not establish a statistically reliable speed difference from last night.','Clip mix differs; this is not a paired same-clip benchmark.','One final incomplete clip was requeued on each PC return and is shown separately from analysis failures.','Idle controller endpoints were exercised; no active Live View/recording samples occurred.','One-core quota utilization is distinct from whole-Pi capacity or thermal throttling.','No recognition changes were made and no new manual recognition-accuracy assessment was performed.'])
(o/'Pi-daytime-20261203-results.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
shutil.copy2(p/'result-final.json',o/'Pi-daytime-20261203-recorder-raw.json')
c=d['controller_pc_absent'];n=night['controller_pc_absent']
text=f'''Three-hour Pi-only test — December 3, 2026

PC stayed online for normal Windows/chat use. Its three analysis helpers were paused after current jobs drained and restarted automatically at {restart}. All three are model-ready, alive and claiming work; Pi is back in standby with no model process. Recovery task completed and removed itself. No claim pause remains.

Measure                         Last night       Three-hour session
Completed Pi clips              38               6
Worker-window hours             {nw['hours']:.4f}          {w['hours']:.4f}
Completed clips/hour            {nw['clips_per_hour']:.4f}           {w['clips_per_hour']:.4f}
Analysis failures               0                {d['analysis_failures']}
Normal PC-return interruption   1                1
Database-busy warnings          0                {d['database_busy_warnings']}
Offline controller requests     {n['requests']}             {c['requests']}
Controller request errors       {n['errors']}                {c['errors']}
Controller p95 latency          {n['p95_seconds']*1000:.1f} ms          {c['p95_seconds']*1000:.1f} ms
Controller maximum latency      {n['max_seconds']*1000:.1f} ms         {c['max_seconds']*1000:.1f} ms

Measured analysis window: {a['window_central']['start']} to {a['window_central']['end']}.
Throughput was {abs(change):.2f}% lower than last night. With only six clips, different contents and a shorter observation period, this does not establish that leaving Windows online reduced Pi performance. Responsiveness was essentially unchanged, with no failed requests or responses over two seconds.

Audit: six accepted leases match six completion logs; seven total attempts. Final clip41072 was retired and queued for PC processing when PC helpers returned, not lost or classified as an analysis failure. No other unfinished attempts or unmatched worker errors. No recorded memory-guard stops; peak sampled worker-tree RSS {out['memory']['peak_worker_tree_mib']:.1f} MiB below the original1536MiB guard. Peak temperature {d['operating_conditions']['peak_temperature_c']:.2f}C; thermal-throttling flags remained0x0. No catalog/journal errors or exposure gaps; queue never empty (minimum {d['operating_conditions']['minimum_queued_jobs']}).

The Pi standby cgroup averaged {100*cpu:.1f}% of its one-core CPU allowance over {out['cpu_observation']['observed_hours']:.3f} sampled active hours. This supports CPU saturation at the chosen quota, not exhaustion of all Pi cores. CPU quota-throttling counters must not be mistaken for thermal throttling. I/O counters remain in the raw resource log for follow-up; cached/pipe bytes are not physical disk bytes.

One Pi slot, AI/CV/proposal threads1/1/1, CPUQuota100%, original memory/reserve guards retained. All171 source pins/config/policy and Pi service PIDs remained unchanged. No model, threshold, frame or identification changes were made. No active Live View/recording session occurred during the test.

Detailed audited evidence: Pi-daytime-20261203-results.json
Original recorder output: Pi-daytime-20261203-recorder-raw.json
Remote run: /home/dan/BlinkDVR/.deployment-checks/pi-daytime-20261203
'''
for x,y in [('clip41072','clip 41072'),('original1536MiB','original 1536 MiB'),('remained0x0','remained 0x0'),('threads1/1/1','threads 1/1/1'),('CPUQuota100%','CPU quota 100%'),('All171','All 171')]:text=text.replace(x,y)
(o/'Pi-daytime-20261203-comparison.txt').write_text(text,encoding='utf-8');print(text)
