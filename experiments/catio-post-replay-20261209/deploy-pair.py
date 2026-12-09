"""Paired cache rollout. Invoke after qualification; never interrupt a lease."""
from pathlib import Path
import json,time,hashlib,shutil,subprocess,sys,os
P=Path(__file__).resolve().parent;R=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');S=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\runtime\source');SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Analyzer-Service');REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';RP='/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209/';N=('identity_candidates.py','identity_analysis.py','cat_review_evidence.py','pc_helper_bridge.py','release_info.py');MARK='BlinkDRS Catio scoring 20261209\n'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def atomic(p,v):
 t=p.with_name(p.name+'.frame-cache-stage');t.write_text(json.dumps(v,indent=2),encoding='utf-8');os.replace(t,p)
def remote(script,timeout=120):return subprocess.run(['dotnet',REMOTE,str(script)],check=True,capture_output=True,text=True,timeout=timeout)
def safe():
 v=json.loads(remote(P/'drain-state.sh').stdout);assert v['pause']==MARK and v['active']==0 and v['qualification']=='complete'and not v['liveview']and v['recording']in('idle','saved'),v
frozen=read(P/'candidate-hashes.json')
for n in N:assert sha(P/'candidate'/n)==frozen[n],n
safe();cfg=read(R/'config.json');assert cfg['enabled']and cfg['max_slots']==3 and len(cfg['source_sha256'])==172
for n,h in cfg['source_sha256'].items():assert sha(S/n)==h,n
manifest=read(R/'package-hashes.json');assert manifest['version']=='1.1.6'and manifest['components']['controller']=='1.2.138'
for n,h in manifest['files'].items():assert sha(R/n)==h and sha(SH/n)==h,n
B=R/('backup-before-prepared-score-139-'+str(int(time.time())));B.mkdir()
for n in N:shutil.copyfile(S/n,B/n)
for n in('config.json','expected-config.json','package-hashes.json','pilot-install.json'):shutil.copyfile(R/n,B/n)
for n in('expected-config.json','package-hashes.json'):shutil.copyfile(SH/n,B/('shared-'+n))
atomic(P/'ready-log-before.json',{str(n):sum('Ready: slot 'in l for l in(R/'data/logs'/('slot-'+str(n)+'.log')).read_text(encoding='utf-8-sig').splitlines())for n in range(1,4)})
atomic(P/'paired-deploy-state.json',dict(phase='stopping_idle_helper',backup=str(B),utc=time.time()))
atomic(R/'config.json',dict(cfg,enabled=False));until=time.time()+180
while True:
 s=read(R/'server-status.json');h=read(R/'data/status.json')
 if s.get('helper_pid')is None and h['state']=='stopped':break
 if time.time()>until:raise TimeoutError('Idle helper failed to stop; source not replaced')
 time.sleep(3)
safe();atomic(P/'dell-idle-proof.json',dict(utc=time.time(),helper_disabled_and_stopped=True,monitor_pid=s['pid']))
for n in('dell-idle-proof.json','deploy-pi.py'):subprocess.run(['dotnet',REMOTE,'upload',str(P/n),RP+n],check=True)
(P/'deploy-pi.sh').write_text('set -eu\npython3 -B '+RP+'deploy-pi.py\n',newline='\n')
try:
 result=remote(P/'deploy-pi.sh');(P/'pi-deploy-console.txt').write_text(result.stdout+result.stderr)
 subprocess.run(['dotnet',REMOTE,'download',RP+'pi-deploy-result.json',str(P/'pi-deploy-result.json')],check=True);assert read(P/'pi-deploy-result.json')['passed'];safe();expected=read(R/'expected-config.json')
 for n in N:
  shutil.copyfile(P/'candidate'/n,S/n);cfg['source_sha256'][n]=sha(S/n);expected['source_sha256'][n]=sha(S/n)
 cfg['enabled']=False;atomic(R/'config.json',cfg)
 for d in(R,SH):atomic(d/'expected-config.json',expected)
 manifest['components']['controller']='1.2.139'
 if 'date_updated'in manifest:manifest['date_updated']='2026-12-09'
 manifest['files']={n:sha(R/n)for n in manifest['files']}
 for d in(R,SH):atomic(d/'package-hashes.json',manifest)
 install=read(R/'pilot-install.json');install['controller_version']='1.2.139';atomic(R/'pilot-install.json',install)
 for n,h in manifest['files'].items():assert sha(R/n)==h and sha(SH/n)==h,n
 assert all(sha(S/n)==h for n,h in cfg['source_sha256'].items())
 atomic(R/'config.json',dict(cfg,enabled=True));atomic(P/'paired-deploy-state.json',dict(phase='deployed_awaiting_readiness',utc=time.time(),backup=str(B),controller='1.2.139'))
 print('Paired scoring code installed with scoring optimization OFF; claims paused pending readiness')
except BaseException:
 atomic(R/'config.json',dict(read(R/'config.json'),enabled=False))
 atomic(P/'paired-deploy-state.json',dict(phase='needs_inspected_rollback',utc=time.time(),backup=str(B)));raise
