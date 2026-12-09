"""Explicitly authorized, bounded private-qualification/idle rollout/live verification."""
from pathlib import Path
import json,time,subprocess,sys,traceback
P=Path(__file__).resolve().parent;REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';RP='/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209/';PY=sys.executable

def state(phase,**fields):
 out=dict(utc=time.time(),phase=phase,**fields);tmp=P/'workflow-status.partial';tmp.write_text(json.dumps(out,indent=2));tmp.replace(P/'workflow-status.json');print(json.dumps(out),flush=True)
def remote(n,timeout=150):
 r=subprocess.run(['dotnet',REMOTE,str(P/n)],capture_output=True,text=True,timeout=timeout)
 if r.returncode:raise RuntimeError(n+': '+r.stdout+r.stderr)
 return r.stdout

def upload(n):subprocess.run(['dotnet',REMOTE,'upload',str(P/n),RP+n],check=True,capture_output=True,timeout=60)
def download(n):subprocess.run(['dotnet',REMOTE,'download',RP+n,str(P/n)],check=True,capture_output=True,timeout=60)
def run(n,timeout=360):
 r=subprocess.run([PY,str(P/n)],capture_output=True,text=True,timeout=timeout);(P/(n+'.console.txt')).write_text(r.stdout+r.stderr)
 if r.returncode:raise RuntimeError(n+': '+r.stdout+r.stderr)
 return r.stdout
try:
 state('waiting_final_private_comparison');end=time.time()+1200
 while True:
  q=json.loads(remote('qualify.sh'))
  if q.get('ready'):assert q['passed'];break
  if time.time()>end:raise TimeoutError('Private comparison deadline; live source unchanged')
  time.sleep(10)
 download('qualification.json');download('candidate-hashes.json')
 state('draining_existing_work');remote('pause-claims.sh');end=time.time()+1500;stable=None
 while True:
  d=json.loads(remote('drain-state.sh'));assert d['pause']=='BlinkDRS Catio scoring 20261209\n'
  if d['active']==0 and not d['liveview']and d['recording']in('idle','saved'):
   stable=stable or time.time()
   if time.time()-stable>=20:break
  else:stable=None
  if time.time()>end:remote('cancel-drain.sh');raise TimeoutError('Drain deadline; unchanged coherent runtime resumed')
  time.sleep(5)
 state('installing_paired_scoring_sources');run('deploy-pair.py')
 state('waiting_three_fresh_worker_models');end=time.time()+300
 while True:
  try:run('dell-ready.py',60);break
  except Exception:
   if time.time()>end:raise
   time.sleep(5)
 for n in ['live-observer.py','live-guard.py']:upload(n)
 state('starting_live_verification');result=remote('start-live.sh');(P/'live-start.json').write_text(result);state('live_verification_running',start=result);end=time.time()+2100
 while True:
  r=json.loads(remote('live-state.sh'))
  if r.get('guard',{}).get('scoring_disabled'):state('live_guard_disabled_prepared_scoring',guard=r['guard'])
  if r['complete']:break
  if time.time()>end:raise TimeoutError('Live observer deadline; inspect live state')
  time.sleep(15)
 state('live_window_complete')
except BaseException as e:state('needs_attention',error=str(e),traceback=traceback.format_exc());raise
