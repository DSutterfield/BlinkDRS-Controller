"""Idle-only Pi rollout of privately qualified exact-frame cache, 2026-12-09."""
from pathlib import Path
import json,hashlib,shutil,sqlite3,time,subprocess,os
from urllib.request import urlopen
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');N=('identity_candidates.py','identity_analysis.py','cat_review_evidence.py','pc_helper_bridge.py','release_info.py');MARK='BlinkDRS Catio scoring 20261209\n'
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def atomic(p,v):
 t=p.with_name(p.name+'.frame-cache-stage');t.write_text(json.dumps(v,indent=2));os.chmod(t,0o600);os.replace(t,p)
def api(e):
 with urlopen('http://127.0.0.1:8000/api/v1/'+e,timeout=3)as r:return json.load(r)
def idle():
 assert(H/'claims-paused').read_text()==MARK
 assert not api('liveview/status')['active'] and api('liveview/recording')['state']in('idle','saved')
 with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as c:assert c.execute("SELECT count(*)FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),)).fetchone()[0]==0
q=read(P/'qualification.json');assert q['passed'] and q['all_three_outputs_exact']
assert read(P/'dell-idle-proof.json')['helper_disabled_and_stopped']is True and time.time()-read(P/'dell-idle-proof.json')['utc']<120
frozen=read(P/'candidate-hashes.json');assert frozen==read(P/'candidate-hashes.json')
for n in N:assert sha(P/'candidate'/n)==frozen[n];compile((P/'candidate'/n).read_text(),n,'exec')
idle();assert api('about')['version']=='1.2.138';cfg=read(H/'config.json');assert cfg['max_slots']==3 and cfg.get('validation_frame_cache_mb',0)==128 and cfg.get('prepared_identity_scoring',False)is False and len(cfg['source_sha256'])==172
for n,h in cfg['source_sha256'].items():assert sha(R/n)==h,n
B=P/'production-backup';B.mkdir(exist_ok=False)
for n in N:shutil.copy2(R/n,B/n)
shutil.copy2(H/'config.json',B/'helper-config.json');os.chmod(B/'helper-config.json',0o600)
policy=R/'.pi-standby-policy.json';shutil.copy2(policy,B/'standby-policy.json');oldpolicy=sha(policy)
drops=subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','DropInPaths','--value'],text=True).split();drop=next(Path(d)for d in drops if '--policy-sha '+oldpolicy in Path(d).read_text());assert drop.parent==Path('/etc/systemd/system/blink-pi-standby.service.d')
unit=drop.read_text();assert unit.count('--policy-sha '+oldpolicy)==1;(B/'standby-dropin.conf').write_text(unit);(B/'standby-dropin-path.txt').write_text(str(drop))
standby=read(H/'pi-fallback/supervisor-status.json');assert standby['state']=='standby'and not standby['model_process_started']
before={u:subprocess.check_output(['systemctl','show',u,'-p','MainPID'],text=True)for u in('blink-identity.service','smbd.service')}
try:
 idle();subprocess.run(['sudo','-n','systemctl','stop','blink-pi-standby.service'],check=True)
 for n in N:
  stage=R/(n+'.frame-cache-stage');stage.write_bytes((P/'candidate'/n).read_bytes());os.replace(stage,R/n);cfg['source_sha256'][n]=sha(R/n)
 cfg['prepared_identity_scoring']=False;cfg['validation_cache_audit_directory']='';atomic(H/'config.json',cfg)
 paired=read(policy);original=dict(paired);paired['source_sha256']=dict(cfg['source_sha256']);atomic(policy,paired)
 assert {k:v for k,v in paired.items()if k!='source_sha256'}=={k:v for k,v in original.items()if k!='source_sha256'}
 (P/'standby-dropin-new.conf').write_text(unit.replace('--policy-sha '+oldpolicy,'--policy-sha '+sha(policy)))
 subprocess.run(['sudo','-n','install','-m','644',str(P/'standby-dropin-new.conf'),str(drop)],check=True);subprocess.run(['sudo','-n','systemctl','daemon-reload'],check=True);subprocess.run(['sudo','-n','systemctl','start','blink-pi-standby.service'],check=True)
 idle();subprocess.run(['sudo','-n','systemctl','restart','blink-dvr.service'],check=True)
 until=time.time()+45
 while True:
  try:
   about=api('about');assert about['version']=='1.2.139'and about['date_updated']=='2026-12-09';assert api('health')['status']=='ok';break
  except Exception:
   if time.time()>until:raise
   time.sleep(1)
 for u,pid in before.items():assert subprocess.check_output(['systemctl','show',u,'-p','MainPID'],text=True)==pid,u
 for n,h in cfg['source_sha256'].items():assert sha(R/n)==h,n
 assert read(policy)['source_sha256']==cfg['source_sha256'] and len(cfg['source_sha256'])==172
 assert subprocess.check_output(['systemctl','is-active','blink-pi-standby.service'],text=True).strip()=='active'
 assert sha(policy)in subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','ExecStart','--value'],text=True)
 assert 'CPUQuotaPerSecUSec=1s'in subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','CPUQuotaPerSecUSec'],text=True)
 standby=read(H/'pi-fallback/supervisor-status.json');assert standby['state']=='standby'and not standby['model_process_started']
 atomic(P/'pi-deploy-result.json',dict(utc=time.time(),passed=True,about=about,files={n:sha(R/n)for n in N},unchanged_services=before,source_files=175,helper_pins=172,cache_mb=128,prepared_scoring=False,standby_policy_paired=True))
except BaseException:
 for n in N:shutil.copy2(B/n,R/n)
 shutil.copy2(B/'helper-config.json',H/'config.json');shutil.copy2(B/'standby-policy.json',policy)
 subprocess.run(['sudo','-n','install','-m','644',str(B/'standby-dropin.conf'),str(drop)],check=True);subprocess.run(['sudo','-n','systemctl','daemon-reload'],check=True);subprocess.run(['sudo','-n','systemctl','restart','blink-pi-standby.service'],check=True)
 idle();subprocess.run(['sudo','-n','systemctl','restart','blink-dvr.service'],check=True)
 atomic(P/'pi-deploy-result.json',dict(utc=time.time(),passed=False,rolled_back=True));raise
