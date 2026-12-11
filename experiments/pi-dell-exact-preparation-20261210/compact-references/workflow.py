"""Finish a drained source-only handover, verify every model, then begin live observation."""
from pathlib import Path
import subprocess,json,time,os,shutil,traceback
P=Path(__file__).resolve().parent;REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';PY='C:/Users/DanSu/AppData/Local/Python/pythoncore-3.13-64/python.exe';RP='/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210/'
def remote(script):return subprocess.run(['dotnet',REMOTE,str(P/script)],capture_output=True,text=True,check=True,timeout=180)
def state(phase,**more):(P/'workflow-state.json').write_text(json.dumps(dict(phase=phase,utc=time.time(),**more),indent=2))
def atomic(p,v):
 t=p.with_name(p.name+'.reference-rollback');t.write_text(json.dumps(v,indent=2));os.replace(t,p)
for n in('live_observer.py','start_live.py','rollback_pi.py'):subprocess.run(['dotnet',REMOTE,'upload',str(P/n),RP+n],check=True)
state('waiting_for_safe_drain');until=time.time()+900
while True:
 v=json.loads(remote('drain-state.sh').stdout)
 if v['active']==0 and not v['liveview']and v['recording']in('idle','saved'):break
 if time.time()>until:raise TimeoutError('Drain deadline; no source files changed')
 time.sleep(5)
try:
 state('paired_source_install');subprocess.run([PY,str(P/'deploy-pair.py')],check=True)
 state('waiting_for_three_fresh_models');until=time.time()+180
 while True:
  result=subprocess.run([PY,str(P/'dell-ready.py')],capture_output=True,text=True)
  if result.returncode==0:(P/'dell-readiness-console.txt').write_text(result.stdout);break
  (P/'last-readiness-error.txt').write_text(result.stderr)
  if time.time()>until:raise RuntimeError('Fresh model readiness deadline')
  time.sleep(4)
 (P/'start-live.sh').write_text('set -eu\npython3 -B '+RP+'start_live.py\n',newline='\n');res=remote('start-live.sh');(P/'live-start-console.txt').write_text(res.stdout+res.stderr);state('live_pilot_running');print(res.stdout,flush=True)
except BaseException:
 state('rolling_back',error=traceback.format_exc());D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');S=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\runtime\source');SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Analyzer-Service');ds=json.loads((P/'paired-deploy-state.json').read_text());B=Path(ds['backup']);cfg=json.loads((D/'config.json').read_text(encoding='utf-8-sig'));atomic(D/'config.json',dict(cfg,enabled=False));time.sleep(15)
 for n in('pc_helper_snapshot.py','pc_helper_bridge.py','release_info.py'):shutil.copyfile(B/n,S/n)
 for n in('expected-config.json','package-hashes.json','pilot-install.json'):shutil.copyfile(B/n,D/n)
 for n in('expected-config.json','package-hashes.json'):shutil.copyfile(B/('shared-'+n),SH/n)
 (P/'rollback.sh').write_text('set -eu\npython3 -B '+RP+'rollback_pi.py\n',newline='\n');remote('rollback.sh');shutil.copyfile(B/'config.json',D/'config.json');state('rolled_back_claims_still_paused');raise
