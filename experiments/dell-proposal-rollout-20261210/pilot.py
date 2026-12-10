"""Observe the qualified handover and a bounded live acceptance window."""
from pathlib import Path
import sys,time,json,subprocess,hashlib
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'candidate'));from json_atomic import atomic_json,read_helper_status
REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer')
def read(p):
 v,e=read_helper_status(p,retry_seconds=5)
 if e:raise OSError(str(e))
 return v
def state(phase,**kw):atomic_json(P/'pilot-state.json',dict(utc=time.time(),phase=phase,**kw))
def remote(n):
 r=subprocess.run(['dotnet',REMOTE,str(P/n)],capture_output=True,text=True,timeout=50)
 if r.returncode:raise RuntimeError(n+': '+r.stdout+r.stderr)
 return r.stdout
state('waiting_for_verified_service_handover');until=time.time()+2400
while True:
 c=read(P/'coordinator-state.json')
 if c['phase']=='deployed_live_pilot':break
 if c['phase']=='needs_inspected_recovery':raise RuntimeError('Service needs inspected recovery before live pilot')
 if time.time()>until:raise TimeoutError('Service handover deadline')
 time.sleep(5)
assert read(P/'service-ready.json')['passed'];start=c['utc'];state('measuring_live_pilot',start_utc=start)
while time.time()<start+1200:
 result=remote('progress.sh');atomic_json(P/'pilot-progress.json',dict(utc=time.time(),summary=result))
 if 'live-safety-alert.json'in result or 'live-observer-error.json'in result:raise RuntimeError('Pilot observer/safety alert: '+result)
 time.sleep(min(30,max(0,start+1200-time.time())))
end=time.time();atomic_json(P/'pilot-window.json',dict(start=start,end=end));state('collecting_live_results');receipt=json.loads(remote('collect-live.sh'));atomic_json(P/'collection-receipt.json',receipt)
subprocess.run(['dotnet',REMOTE,'download','/home/dan/BlinkDVR/.deployment-checks/dell-proposal-rollout-20261210/live-evidence.zip',str(P/'live-evidence.zip')],check=True)
assert hashlib.sha256((P/'live-evidence.zip').read_bytes()).hexdigest()==receipt['zip_sha256']
(P/'rpc-events.jsonl').write_bytes((D/'data/rpc-events.jsonl').read_bytes())
r=subprocess.run([sys.executable,str(P/'analyze-live.py')],capture_output=True,text=True);(P/'analysis-console.txt').write_text(r.stdout+r.stderr);assert r.returncode==0,'Live result analysis failed'
a=read(P/'live-analysis.json');state('live_pilot_passed'if a['passed']else'live_pilot_needs_inspection',accepted=a['accepted'],accepted_per_hour=a['accepted_clips_per_hour']);assert a['passed'],'Inspect live results before finalizing'
remote('finish-observer.sh');print('Live pilot passed; three Dell workers continue in service',flush=True)
