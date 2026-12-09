"""Collect this already-running pilot after its cutoff; no deployments."""
from pathlib import Path
import json,time,subprocess,hashlib,zipfile,sys,traceback
P=Path(__file__).resolve().parent;RP='/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209/';REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll'
def state(phase,**kw):(P/'collection-status.json').write_text(json.dumps(dict(utc=time.time(),phase=phase,**kw),indent=2))
def remote(*args):
 r=subprocess.run(['dotnet',REMOTE,*map(str,args)],capture_output=True,text=True,timeout=180)
 if r.returncode:raise RuntimeError(r.stdout+'\n'+r.stderr)
 return r.stdout
def run(name):
 r=subprocess.run([sys.executable,str(P/name)],capture_output=True,text=True,timeout=180);(P/(name+'.log')).write_text(r.stdout+'\n'+r.stderr)
 if r.returncode:raise RuntimeError(name+': '+r.stdout+'\n'+r.stderr)
try:
 state('waiting_for_live_window')
 until=time.time()+2100
 while json.loads((P/'workflow-status.json').read_text())['phase']!='live_window_complete':
  if time.time()>until:raise TimeoutError('Live workflow cutoff not reached')
  time.sleep(10)
 # The guard wakes every five seconds after the observer writes complete.
 time.sleep(6);state('collecting_pi_evidence');remote(P/'run-postflight.sh');remote('download',RP+'evidence.zip',P/'evidence.zip')
 with zipfile.ZipFile(P/'evidence.zip')as z:
  for n in z.namelist():
   path=Path(n);assert not path.is_absolute()and '..'not in path.parts
   assert (P/path).resolve().is_relative_to(P)
  z.extractall(P)
 m=json.loads((P/'evidence-manifest.json').read_text());assert all(hashlib.sha256((P/n).read_bytes()).hexdigest()==h for n,h in m['files'].items())
 state('collecting_dell_evidence');run('dell-postflight.py');run('analyze.py')
 a=json.loads((P/'analysis.json').read_text());assert a['guard']['observer_complete']and not a['guard']['scoring_disabled']and not a['guard']['monitor_error'];assert not a['live']['new_failed_jobs']and not a['live']['rpc_errors']and not a['live']['scoring_retries'];assert a['live']['catio_post_replay_seconds']['n']>=1
 assert sum(j['frame_cache_verified']for j in a['live']['jobs'])>=3
 assert a['postflight']['original_catio_receipt']['status']=='accepted'and a['postflight']['original_catio_job']['state']=='done'
 assert a['dell']['original_completed_packet_present']and a['dell']['original_receipt_present']
 state('finishing_pilot_logging');remote(P/'finish-live.sh');remote('download',RP+'final-verification.json',P/'final-verification.json');(P/'lan-stop').touch();run('report.py');state('complete',accepted=a['live']['accepted'],catio_post_replay_seconds=a['live']['catio_post_replay_seconds'])
except BaseException as e:state('needs_attention',error=str(e),traceback=traceback.format_exc());raise
