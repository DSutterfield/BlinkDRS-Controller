"""Owned safe drain, private Dell1/2/1 comparison, serial private Pi decisions."""
from pathlib import Path
import json,time,subprocess,traceback,zipfile,hashlib
from json_atomic import atomic_json,read_helper_status
P=Path(__file__).resolve().parent;SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Thread-Qualification-20261214');D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');ROOT=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\thread-qualification-20261214-attempt1');REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';DEST='/home/dan/BlinkDVR/.deployment-checks/dell-thread-qualification-20261214';paused=False;started=False;raw_done=False;finished=False
def status(phase,**values):atomic_json(P/'coordinator-status.json',dict(utc=time.time(),phase=phase,**values))
def read(path):
 value,error=read_helper_status(path,retry_seconds=5)
 if error:raise OSError(str(error))
 return value
def remote(name):
 run=subprocess.run(['dotnet',REMOTE,str(P/name)],capture_output=True,text=True,timeout=50)
 if run.returncode:raise RuntimeError(name+': '+run.stdout+'\n'+run.stderr)
 return run.stdout
def upload(name):
 run=subprocess.run(['dotnet',REMOTE,'upload',str(P/name),DEST+'/'+name],capture_output=True,text=True,timeout=50)
 if run.returncode:raise RuntimeError('Private input transfer failed: '+run.stderr)
def tick():
 value=json.loads(remote('heartbeat.sh'));assert value['health']['status']=='ok'and not value['liveview/status']['active']and value['liveview/recording']['state']in('idle','saved'),'Controller activity takes priority';return value
def renew():atomic_json(SH/'RUN.json',dict(purpose='Dell thread qualification20261214',expires_utc=time.time()+90))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
try:
 status('waiting_for_dell_launcher');deadline=time.time()+3600
 while not(ROOT/'status.json').exists():
  if time.time()>deadline:raise TimeoutError('No Dell launcher; production untouched')
  time.sleep(5)
 assert read(ROOT/'status.json')['state']=='waiting_for_sage'and read(ROOT/'import-selftest.json')['source_models_renderer_verified']
 cfg=read(D/'config.json');assert cfg['enabled']and cfg['max_slots']==3 and cfg['route_ai_threads']==1 and cfg['proposal_ai_threads']==2
 status('draining_live_work');paused=True;remote('pause.sh');stable=None;deadline=time.time()+2400
 while True:
  value=tick();protected=read(Path(r'\\DRS01_SVR\BlinkDRSVerifier')/'status.json')
  if value['active']or value['private_active']or not value['guard_ready']or protected.get('state')!='ready':stable=None
  elif stable is None:stable=time.time()
  if stable is not None and time.time()-stable>=20:break
  if time.time()>deadline:raise TimeoutError('Live drain deadline; existing work retained')
  time.sleep(15)
 status('freezing_private_catalog');snapshot_ready=json.loads(remote('snapshot-status.sh'))['state']=='complete'
 if not snapshot_ready:remote('snapshot-start.sh')
 deadline=time.time()+930
 while True:
  tick();value=json.loads(remote('snapshot-status.sh'));status('freezing_private_catalog',snapshot=value['state'])
  if value['state']=='complete':break
  if value['state']=='stopped':raise RuntimeError('Private snapshot failed: '+value.get('error',''))
  if time.time()>deadline:raise TimeoutError('Private snapshot deadline')
  time.sleep(10)
 status('running_private_dell_threads');renew();started=True;granted=time.time();deadline=granted+3600
 while True:
  tick();renew();value=read(ROOT/'status.json');status('running_private_dell_threads',dell_state=value['state'],mode=value.get('mode'),completed_trials=len(value.get('trial_results',[])))
  if value['state']=='complete':raw_done=True;break
  if value['state']=='stopped':raise RuntimeError('Private Dell comparison stopped: '+value.get('error',''))
  if value['state']=='waiting_for_sage'and time.time()-granted>120:raise TimeoutError('Private start not acknowledged')
  if time.time()>deadline:raise TimeoutError('Private Dell deadline')
  if(ROOT/'resources.jsonl').exists()and time.time()-(ROOT/'resources.jsonl').stat().st_mtime>45:raise RuntimeError('Private safety monitor stale')
  time.sleep(15)
 files={}
 with zipfile.ZipFile(P/'packets.zip','x',zipfile.ZIP_DEFLATED,compresslevel=1)as archive:
  for mode in('baseline-before','candidate'):
   for slot,cid in enumerate((44055,44053,44058),1):
    packet=ROOT/mode/('slot-'+str(slot))/'packet.json';name=str(cid)+'-'+mode+'.json';data=packet.read_bytes();files[name]=hashlib.sha256(data).hexdigest();archive.writestr(name,data)
 atomic_json(P/'qualification-inputs.json',dict(archive_sha256=sha(P/'packets.zip'),files=files,corpus_sha256=read(P/'corpus-receipt.json')['manifest_sha256']))
 tick();upload('packets.zip');upload('qualification-inputs.json');remote('qualification-start.sh');deadline=time.time()+3600
 while True:
  tick();value=json.loads(remote('qualification-status.sh'));atomic_json(P/'qualification-status.json',value);status('checking_private_pi_decisions',state=value['state'],catalog_id=value.get('catalog_id'),mode=value.get('mode'),completed_cases=len(value.get('results',[])))
  if value['state']=='complete':finished=True;break
  if value['state']=='stopped':raise RuntimeError('Private Pi qualification stopped: '+value.get('error',''))
  if time.time()>deadline:raise TimeoutError('Private Pi qualification deadline')
  time.sleep(10)
except BaseException as exc:status('needs_attention',error=str(exc),traceback=traceback.format_exc());raise
finally:
 if paused:
  if started and not raw_done:(ROOT/'STOP').write_text('Stop only owned private workers; production is preserved');time.sleep(8)
  try:remote('stop-private.sh');remote('resume.sh')
  except BaseException as exc:status('resume_pending_independent_guard',error=str(exc))
 if finished:status('private_qualification_complete_claims_resumed')
