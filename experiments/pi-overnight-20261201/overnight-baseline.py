"""Save last night's observed Pi workload, without reading lease manifests."""
from pathlib import Path
from contextlib import closing
from datetime import datetime
from zoneinfo import ZoneInfo
import sqlite3,json,subprocess,time,collections
p=Path(__file__).resolve().parent;owner='PI-fallback-slot-1';now=time.time()
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3))as c:
 c.row_factory=sqlite3.Row
 rows=[dict(r)for r in c.execute("select rowid,catalog_id,accepted_at from pc_helper_leases where status='accepted'and accepted_at>?and owner=?order by accepted_at",(now-48*3600,owner))]
 assert len(rows)==17,('Review baseline selection',len(rows))
 first=rows[0]['accepted_at'];last=rows[-1]['accepted_at']
 preceding=c.execute("select max(accepted_at)from pc_helper_leases where status='accepted'and accepted_at<?and owner<>?",(first,owner)).fetchone()[0]
 following=c.execute("select min(accepted_at)from pc_helper_leases where status='accepted'and accepted_at>?and owner<>?",(last,owner)).fetchone()[0]
raw=subprocess.check_output(['journalctl','-u','blink-pi-standby.service','--since','@'+str(int(preceding)),'--until','@'+str(int(following)+600),'--no-pager','-o','json'],text=True)
entries=[]
for line in raw.splitlines():
 j=json.loads(line);entries.append(dict(at=int(j['__REALTIME_TIMESTAMP'])/1e6,pid=j.get('_PID'),message=j.get('MESSAGE',''),cursor=j.get('__CURSOR')))
(p/'baseline-journal.jsonl').write_text(''.join(json.dumps(j)+'\n'for j in entries))
starts=[j for j in entries if'INFO Pi standby 1.0.0:'in j['message']]
start=min(j['at']for j in starts if preceding<j['at']<first)
stops=[j['at']for j in entries if j['at']>last and 'LostLease: PC helper stopping'in j['message']]
end=min(stops)if stops else following
work=[j for j in entries if start<=j['at']<=end]
errors={j['pid']for j in work if'ERROR Pi standby deferred'in j['message']}
interrupted={j['pid']for j in work if'LostLease:'in j['message']}
failures=errors-interrupted
reasons={pid:list(dict.fromkeys(j['message']for j in work if j['pid']==pid and('IncompleteAnimalAnalysis:'in j['message']or'budget reached'in j['message']or'Error:'in j['message'])))for pid in failures}
fmt=lambda t:datetime.fromtimestamp(t,ZoneInfo('America/Chicago')).isoformat()
out=dict(title='Prior-night Pi baseline before contention fixes',window_start=start,window_end=end,window_start_central=fmt(start),window_end_central=fmt(end),window_definition='First Pi worker launch to interruption when PC returned; reconstructed from journal, not a sampled PC-power interval',hours=(end-start)/3600,accepted=len(rows),unique_clips=len({r['catalog_id']for r in rows}),clips_per_hour=len(rows)/((end-start)/3600),accepted_clips=rows,analysis_failed_worker_pids=sorted(failures),analysis_failed_attempts=len(failures),failure_reasons=reasons,interrupted_worker_pids=sorted(interrupted),database_busy_warnings=sum('database busy'in j['message']for j in work),worker_launches=sum('INFO Pi standby'in j['message']for j in work),last_preceding_pc_accept=preceding,first_following_pc_accept=following,controller_latency_baseline_available=False,limitations=['Prior night had no continuous HTTP-latency recorder.','Window reconstructed from worker logs; tonight also reports a matching first-worker-launch-to-return window.','Different clips and queue availability can affect measured throughput.'])
(p/'baseline.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k not in('accepted_clips','failure_reasons')}))
