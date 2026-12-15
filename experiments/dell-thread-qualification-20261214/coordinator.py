"""Coordinate only the staged private profile and an expiring owned pause."""
from pathlib import Path
import json,time,subprocess,os,traceback
from json_atomic import atomic_json,read_helper_status
P=Path(__file__).resolve().parent;SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Thread-Qualification-20261214');D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');ROOT=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\thread-qualification-20261214-attempt1');REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';paused=False;started=False;finished=False
def status(phase,**kw):atomic_json(P/'coordinator-status.json',dict(utc=time.time(),phase=phase,**kw))
def read_json(path):
 value,error=read_helper_status(path,retry_seconds=5)
 if error:raise OSError(str(error))
 return value
def remote(name):
 r=subprocess.run(['dotnet',REMOTE,str(P/name)],capture_output=True,text=True,timeout=50)
 if r.returncode:raise RuntimeError(name+': '+r.stdout+'\n'+r.stderr)
 return r.stdout
def tick():
 s=json.loads(remote('heartbeat.sh'));assert s['health']['status']=='ok';assert not s['liveview/status']['active']and s['liveview/recording']['state']in('idle','saved'),'Controller priority: stop only private tests';return s
def renew():
 atomic_json(SH/'RUN.json',dict(purpose='Dell thread qualification20261214',expires_utc=time.time()+90))
try:
 status('waiting_for_dell_launcher');until=time.time()+3600
 while not(ROOT/'status.json').exists():
  if time.time()>until:raise TimeoutError('Dell launcher not started; live configuration was untouched')
  time.sleep(5)
 assert read_json(ROOT/'status.json')['state']=='waiting_for_sage'and read_json(ROOT/'import-selftest.json')['source_models_renderer_verified'];cfg=json.loads((D/'config.json').read_text());assert cfg['enabled']and cfg['max_slots']==3 and cfg['route_ai_threads']==1 and cfg['proposal_ai_threads']==2
 status('draining_existing_live_leases');paused=True;remote('pause.sh');stable=None;until=time.time()+2400
 while True:
  s=tick()
  protected=read_json(Path(r'\\DRS01_SVR\BlinkDRSVerifier')/'status.json')
  if s['active']or s['private_active']or not s['guard_ready']or protected.get('state')!='ready':stable=None
  elif stable is None:stable=time.time()
  if stable is not None and time.time()-stable>=20:break
  if time.time()>until:raise TimeoutError('Drain deadline; in-flight work is preserved')
  time.sleep(15)
 status('running_private_three_worker_profile');renew();started=True;until=time.time()+3600;granted=time.time()
 while True:
  tick();renew();s=read_json(ROOT/'status.json');status('running_private_three_worker_profile',dell_state=s['state'],cache_mb=s.get('cache_mb'),completed_trials=len(s.get('trial_results',[])))
  if s['state']=='complete':finished=True;break
  if s['state']=='stopped':raise RuntimeError('Dell private profile stopped: '+s.get('error','See retained logs'))
  if s['state']=='waiting_for_sage'and time.time()-granted>120:raise TimeoutError('Dell parent did not acknowledge grant within120seconds; resume live work')
  if time.time()>until:raise TimeoutError('Private profile deadline')
  if(ROOT/'resources.jsonl').exists()and time.time()-(ROOT/'resources.jsonl').stat().st_mtime>45:raise RuntimeError('Private safety monitor heartbeat is stale')
  time.sleep(15)
except BaseException as e:status('needs_attention',error=str(e),traceback=traceback.format_exc());raise
finally:
 if paused:
  if started and not finished:
   (ROOT/'STOP').write_text('Coordinator stopped: terminate only owned private workers');time.sleep(8)
  try:remote('resume.sh')
  except BaseException as e:status('resume_pending_independent_guard',error=str(e))
 if finished:status('private_profile_complete_claims_resumed')
