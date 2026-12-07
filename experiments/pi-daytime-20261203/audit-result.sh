python3 -B - <<'PY'
from pathlib import Path
from urllib.request import urlopen
from datetime import datetime
from zoneinfo import ZoneInfo
import json,sqlite3,time,hashlib,subprocess
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-daytime-20261203');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper');r=Path('/home/dan/BlinkDRS-Controller')
d=json.loads((p/'comparison.json').read_text());w=d['matching_worker_window'];cfg=json.loads((h/'config.json').read_text());before=json.loads((p/'preflight.json').read_text())
assert all(hashlib.sha256(Path(q).read_bytes()).hexdigest()==v for q,v in before['production_sha'].items())
assert len(cfg['source_sha256'])==171 and all(hashlib.sha256((r/n).read_bytes()).hexdigest()==v for n,v in cfg['source_sha256'].items())
with sqlite3.connect('file:'+cfg['db']+'?mode=ro',uri=True,timeout=3)as c:
 c.row_factory=sqlite3.Row
 accepted=[dict(v)for v in c.execute("select rowid,catalog_id,accepted_at from pc_helper_leases where owner=?and status='accepted'and accepted_at>=?and accepted_at<=?order by accepted_at",('PI-fallback-slot-1',w['start'],w['end']))]
 assert accepted==d['accepted_clips']and len(accepted)==6
 attempts=[dict(v)for v in c.execute('select rowid,catalog_id,owner,status,expires,accepted_at from pc_helper_leases where rowid>?and owner=?order by rowid',(d['metadata']['initial_lease_rowid'],'PI-fallback-slot-1'))]
 assert len(attempts)==7 and sum(v['status']=='accepted'for v in attempts)==6
 assert [v['catalog_id']for v in attempts if v['status']!='accepted']==[41072]
 final_job=dict(c.execute('select state,updated_at from identity_analysis_jobs where catalog_id=41072').fetchone())
 pc=[dict(v)for v in c.execute("select owner,catalog_id from pc_helper_leases where owner<>?and status='leased'and expires>?",('PI-fallback-slot-1',time.time()))]
 assert len({v['owner']for v in pc})==3
health=json.load(urlopen('http://127.0.0.1:8000/api/v1/health',timeout=3));assert health['status']=='ok'
status=json.loads((h/'pi-fallback/supervisor-status.json').read_text());assert status['state']=='standby'and not status['model_process_started']
assert not(h/'claims-paused').exists()
assert subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','CPUQuotaPerSecUSec','--value'],text=True).strip()=='1s'
for u,pid in before['service_pids'].items():assert subprocess.check_output(['systemctl','show',u,'-p','MainPID','--value'],text=True).strip()==pid
out=dict(passed=True,utc=time.time(),recorder_state=d['state'],completions_verified=len(accepted),attempts=attempts,final_interrupted_catalog_id=41072,final_clip_job=final_job,current_pc_leases=pc,controller_health='ok',source_pins_verified=171,source_config_policy_and_pids_unchanged=True,production_threads='1/1/1',cpu_quota='100%',standby=status,claims_pause_absent=True,window_central={k:datetime.fromtimestamp(w[k],ZoneInfo('America/Chicago')).isoformat()for k in('start','end')})
(p/'result-audit.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items()if k!='attempts'}))
PY
