"""Run focused proposal comparison only after previous private cohort exits."""
from pathlib import Path
import json,time,subprocess,sys,os
P=Path(__file__).resolve().parent;W=P.parent/'dell-prepi-20261210';sys.path.insert(0,str(P));from json_atomic import atomic_json,read_helper_status
OLD=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\prepi-20261210-attempt3');NEW=OLD.parent/'proposal-20261210-attempt1';REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll'
def read(p):
 v,e=read_helper_status(p,retry_seconds=5)
 if e:raise OSError(str(e))
 return v
def status(phase):atomic_json(P/'sequence-state.json',dict(phase=phase,utc=time.time()))
assert read(NEW/'status.json')['state']=='waiting_for_sage'and read(NEW/'import-selftest.json')['passed']
status('waiting_for_previous_private_comparison');until=time.time()+1800
while True:
 old=read(OLD/'status.json');c=read(W/'coordinator-status.json')
 if old['state']=='complete'and c['phase']=='private_profile_complete_claims_resumed':break
 if old['state']=='stopped'or c['phase']=='needs_attention':raise RuntimeError('Inspect previous private run before new work')
 if time.time()>until:raise TimeoutError('Previous comparison not finished; focused worker grant not issued')
 time.sleep(5)
subprocess.run(['dotnet',REMOTE,str(P/'verify-resume.sh')],check=True)
status('coordinating_focused_proposal_comparison')
with(P/'coordinator-console.txt').open('w')as f:r=subprocess.run([sys.executable,'-u',str(P/'coordinator.py')],stdout=f,stderr=subprocess.STDOUT)
assert r.returncode==0,'Focused coordinator needs inspection; existing guard preserves analysis'
status('focused_comparison_finished_claims_resumed')
