"""Stage only after a qualified full drain; await real LOCAL SERVICE proof."""
from pathlib import Path
import sys,json,hashlib,subprocess,time,shutil
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'candidate'));from json_atomic import atomic_json,read_helper_status
D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');S=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\runtime\source');SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Analyzer-Service');REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll'
def read(p):
 v,e=read_helper_status(p,retry_seconds=5)
 if e:raise OSError(str(e))
 return v
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
backup=None
def state(phase,**kw):atomic_json(P/'deploy-state.json',dict(utc=time.time(),phase=phase,backup=str(backup)if backup else None,**kw))
def safe():
 r=subprocess.run(['dotnet',REMOTE,str(P/'drain-state.sh')],capture_output=True,text=True,timeout=50);assert r.returncode==0,r.stdout+r.stderr;v=json.loads(r.stdout)
 assert v['active']==0 and v['health']['status']=='ok'and not v['liveview/status']['active']and v['liveview/recording']['state']in('idle','saved'),v
def wait_stopped():
 until=time.time()+180
 while True:
  s=read(D/'server-status.json');h=read(D/'data/status.json')
  if s.get('helper_pid')is None and h['state']=='stopped':return
  if time.time()>until:raise TimeoutError('Drained helper did not stop')
  time.sleep(3)
try:
 q=read(P/'qualification.json');assert q['passed']and q['performance_winner']==2 and q['exact_packets']==3
 hashes=read(P/'bundle-hashes.json');assert all(sha(P/'bundle'/n)==h for n,h in hashes.items());safe()
 cfg=read(D/'config.json');old_manifest=read(D/'package-hashes.json');assert cfg['enabled']and cfg['proposal_ai_threads']==1 and cfg['route_ai_threads']==1 and cfg['max_slots']==3 and cfg['pet_feature_cache_mb']==8 and cfg['overlap_claim_preparation']is True
 assert old_manifest['version']=='1.1.7'and len(cfg['source_sha256'])==172
 assert all(sha(S/n)==h for n,h in cfg['source_sha256'].items())
 assert all(sha(D/n)==h and sha(SH/n)==h for n,h in old_manifest['files'].items())
 assert not(D/'worker_budgets.py').exists()and not(SH/'worker_budgets.py').exists(),'Inspect an existing policy module before replacing it'
 backup=D/('backup-before-proposal-118-'+str(int(time.time())));backup.mkdir()
 for root,prefix in((D,''),(SH,'shared-')):
  for n in set(old_manifest['files'])|{'package-hashes.json','config.json','pilot-install.json','RUNBOOK.txt'}:
   if(root/n).is_file():shutil.copyfile(root/n,backup/(prefix+n))
 before={str(n):sum('Ready: slot 'in l for l in(D/'data/logs'/f'slot-{n}.log').read_text(encoding='utf-8-sig').splitlines())for n in range(1,4)};atomic_json(P/'ready-log-before.json',before)
 state('stopping_drained_helper');atomic_json(D/'config.json',dict(cfg,enabled=False));wait_stopped();safe()
 new=read(P/'bundle/package-hashes.json');assert new['version']=='1.1.8'and len(new['files'])==13
 for root in(D,SH):
  for n in new['files']:shutil.copyfile(P/'bundle'/n,root/n)
  shutil.copyfile(P/'bundle/RUNBOOK.txt',root/'RUNBOOK.txt');atomic_json(root/'package-hashes.json',new)
 cfg['proposal_ai_threads']=2;atomic_json(D/'config.json',dict(cfg,enabled=False))
 install=read(D/'pilot-install.json');assert install['version']=='1.1.2';install.update(wrapper_version='1.1.8',wrapper_date_updated='2026-12-10',monitor_version='1.1.3',monitor_date_updated='2026-12-10');atomic_json(D/'pilot-install.json',install)
 assert all(sha(D/n)==h and sha(SH/n)==h for n,h in new['files'].items())
 staged=time.time();state('awaiting_administrator_restart',staged_utc=staged,claims_paused=True,helper_disabled=True,files_hash_verified=13)
 print('Matched update staged and backed up. Administrator monitor restart is required on Dell.',flush=True)
 until=time.time()+900
 while True:
  startup=read(D/'startup-check.json');server=read(D/'server-status.json')
  if startup.get('version')=='1.1.3'and startup['utc']>=staged and startup['passed']and server['version']=='1.1.3':break
  if server.get('version')=='1.1.3'and server.get('state')=='error':raise RuntimeError('New monitor startup failed: '+str(server.get('error')))
  if time.time()>until:raise TimeoutError('Administrator restart not completed; inspect and restore backup before ending work')
  time.sleep(3)
 assert startup['principal']=='LOCAL SERVICE'and startup['session_id']==0 and startup['models']['passed']and startup['models']['claims_made']==0
 assert startup['thread_check']['threads']==dict(BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS='2')and startup['thread_check']['pi_proposal_threads']==1
 assert startup['models']['torch_threads']==[1,1,1]and startup['models']['opencv_threads']==[1,1,1]and startup['models']['proposal_threads']==[2,2,2]
 safe();assert not read(D/'config.json')['enabled'];atomic_json(D/'config.json',dict(cfg,enabled=True));state('waiting_for_three_ready_workers')
 until=time.time()+480
 while True:
  server=read(D/'server-status.json');helper=read(D/'data/status.json');wrapper=read(D/'wrapper-status.json');ready=[]
  for n in range(1,4):
   lines=(D/'data/logs'/f'slot-{n}.log').read_text(encoding='utf-8-sig').splitlines()
   if sum('Ready: slot 'in l for l in lines)>before[str(n)]:
    last=next(l for l in reversed(lines)if 'Ready: slot 'in l)
    if 'Torch 1 / OpenCV 1 threads'in last:ready.append(last)
  if len(ready)==3 and wrapper['version']=='1.1.8'and server['version']=='1.1.3'and server.get('helper_pid')==helper.get('pid')and helper['state']=='running'and len(helper['slots'])==3 and all(v['alive']for v in helper['slots'].values())and time.time()-helper['updated_at']<20:break
  if time.time()>until:raise TimeoutError('Three actual workers did not become ready')
  time.sleep(5)
 assert read(D/'config.json')==dict(read(backup/'config.json'),proposal_ai_threads=2)
 assert all(sha(D/n)==h and sha(SH/n)==h for n,h in new['files'].items())
 proof=dict(passed=True,utc=time.time(),monitor_pid=server['pid'],monitor_version='1.1.3',helper_pid=helper['pid'],wrapper_version='1.1.8',workers=3,torch_cv_threads=[1,1],local_proposal_threads=2,pi_threads=1,ready_lines=ready,startup=startup,source_pins=172,package_hashes=13,pet_cache_mb=8)
 atomic_json(P/'service-ready.json',proof);state('service_ready_claims_still_owned_paused',monitor_pid=server['pid']);print('LOCAL SERVICE qualification and three actual models ready; coordinator may release its pause',flush=True)
except BaseException as exc:
 state('needs_inspected_recovery',error=str(exc));raise
