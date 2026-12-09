"""Copy only bounded non-secret Dell telemetry, never connections or credentials."""
from pathlib import Path
import json,time,hashlib,collections,datetime
P=Path(__file__).resolve().parent;R=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
proof=read(P/'dell-ready-proof.json');ready=datetime.datetime.strptime(proof['ready_log_lines'][-1][:23],'%Y-%m-%d %H:%M:%S,%f').replace(tzinfo=datetime.timezone.utc).timestamp();log_offset=round((proof['utc']-ready)/3600)*3600;assert abs(proof['utc']-ready-log_offset)<120
all_logs=[]
for n in range(1,4):
 for log in(R/'data/logs').glob('slot-'+str(n)+'.log*'):
  for line in log.read_text(encoding='utf-8-sig',errors='replace').splitlines():
   try:utc=datetime.datetime.strptime(line[:23],'%Y-%m-%d %H:%M:%S,%f').replace(tzinfo=datetime.timezone.utc).timestamp()+log_offset
   except ValueError:continue
   all_logs.append(dict(utc=utc,slot=n,line=line))
all_events=[];partial=0
for line in(R/'data/rpc-events.jsonl').read_text(encoding='utf-8-sig').splitlines():
 try:all_events.append(json.loads(line))
 except ValueError:partial+=1
for label in ['control','pilot']:
 D=P/label;c=read(D/'config.json');lo=c['window_start_utc'];hi=c['window_end_utc'];events=[r for r in all_events if lo<=r['utc']<hi]
 tokens={r.get('token')for r in events if r.get('server_status')=='accepted'}
 context=[r for r in all_events if r.get('token')in tokens and r.get('action')=='claim']
 (D/'dell-claim-context.json').write_text(json.dumps(context,indent=2))
 (D/'dell-rpc-events.jsonl').write_text(''.join(json.dumps(e)+'\n'for e in events));out=dict(utc=time.time(),bounded_window=[lo,hi],rpc_accepted=sum(r.get('server_status')=='accepted'for r in events),returned_attempts=sum(r['action']=='release'for r in events),errors=dict(collections.Counter(r.get('server_error')or r.get('error')for r in events if r.get('server_error')or r.get('error'))),database_busy=sum(any(t in json.dumps(r).lower()for t in ['database is locked','database is busy','database busy','sqlite_busy','sqlite_locked','catalog is busy'])for r in events),scoring_retries=sum(r.get('scoring_retries',0)or 0 for r in events),partial_lines=partial)
 bounded_logs=[r for r in all_logs if lo<=r['utc']<hi];(D/'dell-slot-logs.json').write_text(json.dumps(bounded_logs,indent=2));out['slot_database_busy_warnings']=sum(any(t in r['line'].lower()for t in ['database is locked','database is busy','database busy','sqlite_busy','sqlite_locked','catalog is busy'])for r in bounded_logs);out['log_utc_offset_seconds']=log_offset
 (D/'dell-summary.json').write_text(json.dumps(out,indent=2));print(label,json.dumps(out))
c=read(R/'config.json');s=read(R/'data/status.json');m=read(R/'package-hashes.json');status=read(R/'server-status.json');assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in m['files'].items());out=dict(utc=time.time(),enabled=c['enabled'],workers=c['max_slots'],torch_threads=c['route_ai_threads'],proposal_threads=c['proposal_ai_threads'],helper_pid=s['pid'],slots=s['slots'],status_age_seconds=time.time()-s['updated_at'],monitor_pid=status['pid'],monitor_state=status['state'],package_hashes_verified=len(m['files']),components=m['components']);(P/'dell-postflight.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
