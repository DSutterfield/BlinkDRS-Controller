"""Qualified wrapper-only rollout after an owned, expiring claim drain."""
from pathlib import Path
import json,time,hashlib,shutil,subprocess,os,traceback
P=Path(__file__).resolve().parent
D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer')
S=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\runtime\source')
SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Analyzer-Service')
REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll'
RP='/home/dan/BlinkDVR/.deployment-checks/pi-doorway-20261210/'
def read(p):
 for attempt in range(20):
  try:return json.loads(p.read_text(encoding='utf-8-sig'))
  except (OSError,ValueError):
   if attempt==19:raise
   time.sleep(.2)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def atomic(p,v):
 t=p.with_name(p.name+'.doorway-stage');t.write_text(json.dumps(v,indent=2),encoding='utf-8')
 for attempt in range(25):
  try:os.replace(t,p);return
  except PermissionError:
   if attempt==24:raise
   time.sleep(.2)
def state(phase,**kw):atomic(P/'deploy-state.json',dict(utc=time.time(),phase=phase,**kw))
def remote(n):
 r=subprocess.run(['dotnet',REMOTE,str(P/n)],capture_output=True,text=True,timeout=50)
 if r.returncode:raise RuntimeError(n+': '+r.stdout+r.stderr)
 return r.stdout
def tick():
 v=json.loads(remote('heartbeat.sh'));assert v['health']['status']=='ok';return v
def idle(v):return not v['active'] and not v['liveview/status']['active'] and v['liveview/recording']['state']in('idle','saved')
def ready(before):
 c=read(D/'config.json');s=read(D/'server-status.json');h=read(D/'data/status.json');w=read(D/'wrapper-status.json')
 assert c['enabled'] and c['max_slots']==3 and c['route_ai_threads']==c['proposal_ai_threads']==1 and c['pet_feature_cache_mb']==8
 assert s['state']=='enabled' and s['helper_pid']==h['pid'] and h['state']=='running' and time.time()-s['utc']<20 and time.time()-h['updated_at']<20
 assert not s['helper_status_read']['stale'] and not s['helper_status_read']['error']
 assert len(h['slots'])==3 and all(v['alive']for v in h['slots'].values())
 assert w['version']==('1.1.7'if c.get('overlap_claim_preparation')else'1.1.6')
 lines=[]
 for n in range(1,4):
  log=(D/'data/logs'/f'slot-{n}.log').read_text(encoding='utf-8-sig').splitlines()
  assert sum('Ready: slot 'in l for l in log)>before[str(n)]
  last=next(l for l in reversed(log)if 'Ready: slot 'in l);assert 'Torch 1 / OpenCV 1 threads'in last;lines.append(last)
 return dict(passed=True,utc=time.time(),helper_pid=h['pid'],monitor_pid=s['pid'],wrapper=w,slots=h['slots'],ready_lines=lines,model_threads=1,workers=3)
def wait_ready(before):
 until=time.time()+480
 while True:
  tick()
  try:return ready(before)
  except (AssertionError,KeyError,OSError):
   if time.time()>until:raise
   time.sleep(10)
def wait_stopped(require_idle=True):
 until=time.time()+180
 while True:
  v=tick()
  if require_idle:assert idle(v),'Controller priority activity began; retain current files'
  s=read(D/'server-status.json');h=read(D/'data/status.json')
  if s.get('helper_pid')is None and h['state']=='stopped':return
  if time.time()>until:raise TimeoutError('Idle helper failed to stop')
  time.sleep(3)
q=read(P/'qualification.json');assert q['passed']and sha(P/'analyzer_wrapper.py')==q['wrapper_sha256']
c=read(D/'config.json');e=read(D/'expected-config.json');m=read(D/'package-hashes.json')
assert c['enabled']and c['max_slots']==3 and c['pet_feature_cache_mb']==8 and c['route_ai_threads']==c['proposal_ai_threads']==1
assert not c.get('overlap_claim_preparation') and len(c['source_sha256'])==172
assert all(sha(S/n)==h for n,h in c['source_sha256'].items())
assert m['version']=='1.1.6'and m['components']['controller']=='1.2.139'
assert all(sha(D/n)==h and sha(SH/n)==h for n,h in m['files'].items())
paused=False;changed=False;backup=None;before=None
try:
 state('draining_existing_leases');paused=True;remote('pause.sh');stable=None;deadline=time.time()+2400
 while True:
  v=tick()
  stable=(stable or time.time())if idle(v)else None
  if stable and time.time()-stable>=30:break
  if time.time()>deadline:raise TimeoutError('Drain timed out; in-flight work retained')
  time.sleep(10)
 backup=D/('backup-before-doorway-117-'+str(int(time.time())));backup.mkdir()
 names=('analyzer_wrapper.py','config.json','expected-config.json','package-hashes.json','pilot-install.json')
 for n in names:shutil.copyfile(D/n,backup/n)
 for n in('analyzer_wrapper.py','expected-config.json','package-hashes.json'):shutil.copyfile(SH/n,backup/('shared-'+n))
 before={str(n):sum('Ready: slot 'in l for l in(D/'data/logs'/f'slot-{n}.log').read_text(encoding='utf-8-sig').splitlines())for n in range(1,4)}
 atomic(P/'ready-log-before.json',before);state('stopping_drained_helper',backup=str(backup));changed=True
 atomic(D/'config.json',dict(c,enabled=False));wait_stopped()
 assert idle(tick())
 for d in(D,SH):shutil.copyfile(P/'analyzer_wrapper.py',d/'analyzer_wrapper.py')
 c['overlap_claim_preparation']=True;e['overlap_claim_preparation']=True
 atomic(D/'config.json',dict(c,enabled=False))
 for d in(D,SH):atomic(d/'expected-config.json',e)
 m['version']='1.1.7';m['date_updated']='2026-12-10';m['components']['wrapper']='1.1.7'
 m['files']={n:sha(D/n)for n in m['files']}
 for d in(D,SH):atomic(d/'package-hashes.json',m)
 install=read(D/'pilot-install.json');install['wrapper_version']='1.1.7';install['wrapper_date_updated']='2026-12-10';atomic(D/'pilot-install.json',install)
 assert all(sha(D/n)==h and sha(SH/n)==h for n,h in m['files'].items())
 assert c['source_sha256']==read(backup/'config.json')['source_sha256']
 atomic(D/'config.json',dict(c,enabled=True));state('waiting_for_three_ready_workers',backup=str(backup))
 proof=wait_ready(before);atomic(P/'dell-ready-proof.json',proof)
 remote('resume.sh');paused=False;state('deployed_live_pilot',backup=str(backup),wrapper='1.1.7',pet_cache_mb=8)
 print('Wrapper1.1.7 ready: three workers, model threads1, overlap enabled, claims resumed',flush=True)
except BaseException as exc:
 state('recovering',error=str(exc),backup=str(backup))
 if changed and backup:
  atomic(D/'config.json',dict(read(D/'config.json'),enabled=False));wait_stopped(require_idle=False)
  for n in names:
   if n!='config.json':shutil.copyfile(backup/n,D/n)
  for n in('analyzer_wrapper.py','expected-config.json','package-hashes.json'):shutil.copyfile(backup/('shared-'+n),SH/n)
  atomic(D/'config.json',dict(read(backup/'config.json'),enabled=True));wait_ready(before)
  state('rolled_back_verified',error=str(exc),backup=str(backup))
 raise
finally:
 if paused:
  # Releasing a pause never cancels an analysis. Guard is independent if SSH fails.
  try:remote('resume.sh')
  except BaseException:state('resume_pending_guard',backup=str(backup))
