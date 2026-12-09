set -eu
python3 - <<'PY'
from pathlib import Path
import json,time,sqlite3,statistics,math,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');D=P/'live';c=json.loads((D/'config.json').read_text());now=time.time();r=[json.loads(l)for l in(D/'samples.jsonl').read_text().splitlines()];last=r[-1];a=[]
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2)as db:
 accepted=dict(db.execute("SELECT token,catalog_id FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?AND accepted_at<?",(c['window_start_utc'],c['window_end_utc'])));active=[row[0]for row in db.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'AND expires>?",(now,))]
 db.row_factory=sqlite3.Row;active_metadata=[dict(r)for r in db.execute('SELECT id,device_name_snapshot,duration_ms,file_size_bytes FROM clips WHERE id IN('+','.join('?'for _ in active)+')',active)]if active else[]
for f in(D/'cache-audit').glob('*.json'):a.append(json.loads(f.read_text()))
with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2)as db:
 times=dict(db.execute("SELECT token,accepted_at FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=?AND accepted_at<?",(c['window_start_utc'],c['window_end_utc'])))
gaps=[dict(catalog_id=x['catalog_id'],post_replay_seconds=times[x['token']]-x['finished_utc'])for x in a if x['token']in times]
health=[x['api']['health']for x in r];values=sorted(x['seconds']for x in health);cache=[x for x in a if x['metrics'].get('enabled')];hits={x['token']for x in cache if x['token']in accepted and x['metrics'].get('completed')and x['metrics'].get('frames_cleared')and x['metrics'].get('hits',0)>0 and x['error']is None};peaks=[int(p['limits']['memory.peak'])for x in r for p in x['processes']if p['limits'].get('memory.peak','').isdigit()]
out=dict(post_replay_gaps=gaps,utc=now,minutes_remaining=max(0,(c['window_end_utc']-now)/60),accepted=len(accepted),accepted_ids=list(accepted.values()),active_ids=active,active_metadata=active_metadata,accepted_cache_hit_completed=len(hits),replay_audits=len(a),replay_errors=[dict(catalog_id=x['catalog_id'],error=x['error'])for x in a if x['error']],cache_peak_mib=max((x['metrics'].get('peak_bytes',0)for x in cache),default=0)/1048576,observed_job_cgroup_peak_mib=max(peaks,default=0)/1048576,host_available_min_mib=min(x['available_bytes']for x in r)/1048576,health_failures=sum(not x['ok']for x in health),health_p95_ms=values[math.ceil(.95*len(values))-1]*1000,last_sample_age=now-last['utc'],guard_active=subprocess.check_output(['systemctl','is-active','blink-catio-live-guard-20261209.service'],text=True).strip()if not(D/'guard-result.json').exists()else'finished',complete=(D/'complete.json').exists())
if(D/'guard-result.json').exists():out['guard']=json.loads((D/'guard-result.json').read_text())
print(json.dumps(out,indent=2))
PY
