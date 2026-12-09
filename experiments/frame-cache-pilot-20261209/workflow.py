"""Bounded, explicitly authorized qualification-to-pilot workflow, 2026-12-09."""
from pathlib import Path
import json,time,subprocess,sys,traceback,zipfile
P=Path(__file__).resolve().parent;REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';RP='/home/dan/BlinkDVR/.deployment-checks/frame-cache-pilot-20261209/';PY=sys.executable

def state(phase,**kw):
 v=dict(utc=time.time(),phase=phase,**kw);t=P/'workflow-status.partial';t.write_text(json.dumps(v,indent=2));t.replace(P/'workflow-status.json');print(json.dumps(v),flush=True)
def remote(file,timeout=150):
 r=subprocess.run(['dotnet',REMOTE,str(P/file)],capture_output=True,text=True,timeout=timeout)
 if r.returncode:raise RuntimeError(file+': '+r.stdout+r.stderr)
 return r.stdout

def run(file,timeout=300):
 r=subprocess.run([PY,str(P/file)],capture_output=True,text=True,timeout=timeout);(P/(file+'.console.txt')).write_text(r.stdout+r.stderr)
 if r.returncode:raise RuntimeError(file+': '+r.stdout+r.stderr)
 return r.stdout

def upload(file):subprocess.run(['dotnet',REMOTE,'upload',str(P/file),RP+file],check=True,timeout=60,capture_output=True)
def download(file):subprocess.run(['dotnet',REMOTE,'download',RP+file,str(P/file)],check=True,timeout=60,capture_output=True)
try:
 state('waiting_for_qualification');until=time.time()+4500
 while True:
  q=json.loads(remote('workflow-state.sh'))
  if q['qualification_phase']=='stopped':raise RuntimeError('Private qualification stopped: '+str(q['qualification_error']))
  if q['qualification_phase']=='complete':assert q['qualification_results']==5;break
  if time.time()>until:raise TimeoutError('Qualification monitoring deadline; production unchanged')
  time.sleep(15)
 download('qualification-completion.json');download('qualification-candidate-hashes.json');download('candidate-hashes.json')
 assert json.loads((P/'qualification-completion.json').read_text())['error']is None
 assert json.loads((P/'qualification-candidate-hashes.json').read_text())==json.loads((P/'candidate-hashes.json').read_text())
 state('draining_existing_work');remote('pause-claims.sh');until=time.time()+1500;stable=None
 while True:
  d=json.loads(remote('drain-state.sh'));assert d['pause']=='BlinkDRS frame cache pilot 20261209\n'
  if d['active']==0 and not d['liveview']and d['recording']in('idle','saved'):
   stable=stable or time.time()
   if time.time()-stable>=20:break
  else:stable=None
  if time.time()>until:
   remote('cancel-drain.sh');raise TimeoutError('Drain deadline; new claims resumed with unchanged source')
  time.sleep(5)
 state('installing_paired_sources_cache_off');run('deploy-pair.py',timeout=360)
 state('waiting_for_three_fresh_worker_models');until=time.time()+300
 while True:
  try:run('dell-ready.py',timeout=60);break
  except Exception:
   if time.time()>until:raise
   time.sleep(5)
 for f in ['pilot-guard.py','postflight.py','collect-evidence.py']:upload(f)
 state('starting_30_minute_live_pilot');response=remote('start-pilot.sh');(P/'pilot-start-console.txt').write_text(response);state('live_pilot_running',start=response);until=time.time()+2100
 while True:
  q=json.loads(remote('workflow-state.sh'))
  if q.get('guard',{}).get('cache_disabled'):state('pilot_cache_disabled_by_guard',guard=q['guard'])
  if q['pilot_complete']:break
  if time.time()>until:raise TimeoutError('Pilot observer deadline; inspect before finishing')
  time.sleep(15)
 state('collecting_bounded_audit');time.sleep(6)
 (P/'postflight.sh').write_text('set -eu\npython3 -B '+RP+'postflight.py\npython3 -B '+RP+'collect-evidence.py\n',newline='\n');remote('postflight.sh');download('evidence.zip')
 with zipfile.ZipFile(P/'evidence.zip')as z:
  for name in z.namelist():assert not Path(name).is_absolute()and '..'not in Path(name).parts
  z.extractall(P)
 run('dell-postflight.py');run('analyze.py');state('pilot_audit_ready')
except BaseException as e:state('needs_attention',error=str(e),traceback=traceback.format_exc());raise
