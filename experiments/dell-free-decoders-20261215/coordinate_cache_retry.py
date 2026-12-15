from pathlib import Path
import json,time,subprocess,traceback
from json_atomic import atomic_json
P=Path(__file__).resolve().parent;REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';paused=False

def remote(name):
 r=subprocess.run(['dotnet',REMOTE,str(P/name)],capture_output=True,text=True,timeout=50)
 if r.returncode:raise RuntimeError(name+': '+r.stdout+'\n'+r.stderr)
 return r.stdout

def status(phase,**fields):atomic_json(P/'cache-retry-coordinator-status.json',dict(utc=time.time(),phase=phase,**fields))
try:
 paused=True;remote('pause.sh');status('draining_live_work_for_correct_cache_replay');stable=None;deadline=time.time()+2400
 while True:
  value=json.loads(remote('heartbeat.sh'))
  assert value['health']['status']=='ok'and not value['liveview/status']['active']and value['liveview/recording']['state']in('idle','saved'),'Controller activity takes priority'
  if value['active']or value['private_active']or not value['guard_ready']:stable=None
  elif stable is None:stable=time.time()
  if stable is not None and time.time()-stable>=20:break
  if time.time()>deadline:raise TimeoutError('Safe drain deadline')
  time.sleep(15)
 remote('retry-start.sh');status('running_corrected_cache_quality_checks');deadline=time.time()+3600
 while True:
  value=json.loads(remote('heartbeat.sh'));assert value['health']['status']=='ok'and not value['liveview/status']['active']and value['liveview/recording']['state']in('idle','saved'),'Controller activity takes priority'
  result=json.loads(remote('retry-status.sh'));atomic_json(P/'qualification-status.json',result);status('running_corrected_cache_quality_checks',state=result['state'],stage=result.get('stage'),catalog_id=result.get('catalog_id'),mode=result.get('mode'),completed_cases=len(result.get('results',[])))
  if result['state']=='complete':break
  if result['state']=='stopped':raise RuntimeError(result.get('error','Private qualification stopped'))
  if time.time()>deadline:raise TimeoutError('Private qualification deadline')
  time.sleep(10)
 status('corrected_cache_quality_complete')
except BaseException as exc:status('needs_attention',error=str(exc),traceback=traceback.format_exc());raise
finally:
 if paused:remote('stop-private.sh');remote('resume.sh')
