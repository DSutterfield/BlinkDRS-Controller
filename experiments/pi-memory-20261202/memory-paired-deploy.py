"""Guarded, reversible paired-source Pi cutover; invoked only after full proofs."""
from pathlib import Path
import json,sqlite3,subprocess,hashlib,shutil,time,sys,importlib.util
from urllib.request import urlopen
p=Path('/home/dan/BlinkDVR/.deployment-checks/pi-memory-20261202');d=p/'paired-deploy'
r=Path('/home/dan/BlinkDRS-Controller');h=Path('/home/dan/.local/share/BlinkDRS/pc-helper')
sha=lambda q:hashlib.sha256(q.read_bytes()).hexdigest()
get=lambda e:json.load(urlopen('http://127.0.0.1:8000/api/v1/'+e,timeout=3))
run=lambda *args:subprocess.run(['sudo','-n',*map(str,args)],check=True,capture_output=True,text=True)
files={'animal_review_routes.py':'animal_review_routes_memory.py','route_frame_store.py':'route_frame_store.py','release_info.py':'memory-release-info.py','pc_helper_background.py':'memory-pc-helper-background.py','pi_fallback_worker.py':'pi_memory_worker_candidate.py'}
unit=Path('/etc/systemd/system/blink-pi-standby.service.d')/('z'*80+'-standby102-20261201.conf')
services=('blink-dvr.service','blink-identity.service','blink-pi-standby.service')
def idle():
 assert not get('liveview/status')['active']and get('liveview/recording')['state']in('idle','saved')
def drained(cfg):
 with sqlite3.connect('file:'+cfg['db']+'?mode=ro',uri=True,timeout=3)as c:
  assert not c.execute("select 1 from pc_helper_leases where status='leased'and expires>?",(time.time(),)).fetchone(),'Active helper analyses still draining'
  state=c.execute('select state from identity_worker_status where id=1').fetchone()
  assert state and state[0]=='ready','Pi identity worker is not idle'
def install(src,dst):run('install','-o','dan','-g','dan','-m','644',src,dst)
def wait_health():
 for _ in range(180):
  try:
   if get('health')['status']=='ok':return
  except Exception:pass
  time.sleep(1)
 raise RuntimeError('Controller did not become healthy')
def restore():
 for u in reversed(services):run('systemctl','stop',u)
 for name in files:
  backup=d/'before'/name
  if backup.exists():install(backup,r/name)
  elif name=='route_frame_store.py':
   target=r/name
   assert target.resolve().parent==r.resolve()
   target.unlink(missing_ok=True)
 install(d/'before/config.json',h/'config.json');install(d/'before/policy.json',r/'.pi-standby-policy.json')
 run('install','-m','644',d/'before/override.conf',unit);run('systemctl','daemon-reload')
 for u in services:run('systemctl','start',u)
 wait_health()
if sys.argv[1]=='prepare':
 check=json.loads((p/'profile-comparison.json').read_text())
 assert {v['mode']for v in check['comparisons']}=={'released','lean','full-release','bank-replay','full-banked-reference'}
 assert all(v['passed']and all(v[k]['byte_identical']for k in('replayed.json','published.json','review-state.json'))for v in check['comparisons'])
 for mode,cid in(('full-banked',40906),('full-banked-reference',40907)):
  result=json.loads((p/f'profile-{mode}-{cid}/result.json').read_text());assert result['passed']
  if cid==40907:assert result['packet_identical_to_retained']
  profile=next(v for v in check['profiles']if v['mode']==mode)
  assert profile['peak_worker_tree_mib']<1536 and profile['http']['errors']==0
 for name in('handoff-regression.json','frame-store-regression.json','spool-cleanup-regression.json','motion-equivalence-regression.json','association-scope-regression.json','regression.json'):
  assert json.loads((p/name).read_text())['passed']
 assert json.loads((p/'run-status.json').read_text())['state']=='complete'
 baseline_cfg=json.loads((p/'base-config.json').read_text())
 for name,digest in baseline_cfg['source_sha256'].items():
  expected=sha(p/'animal_review_routes_memory.py')if name=='animal_review_routes.py'else digest
  assert sha(p/'source'/name)==expected,'Private source changed: '+name
 assert sha(p/'source/route_frame_store.py')==sha(p/'route_frame_store.py')
 idle();cfg=json.loads((h/'config.json').read_text());policy=json.loads((r/'.pi-standby-policy.json').read_text())
 assert cfg['source_sha256']==policy['source_sha256']and len(cfg['source_sha256'])==170
 assert all(sha(r/n)==v for n,v in cfg['source_sha256'].items())
 assert sha(r/'animal_review_routes.py')=='f2ccc4bc622021bb3a41a6aa33681d05ac91501c12640fce32ea74353130f959'
 assert not(r/'route_frame_store.py').exists()
 (d/'before').mkdir(parents=True,exist_ok=False)
 for name,staged in files.items():
  compile((p/staged).read_text(),name,'exec')
  if(r/name).exists():shutil.copy2(r/name,d/'before'/name)
 for src,name in((h/'config.json','config.json'),(r/'.pi-standby-policy.json','policy.json'),(unit,'override.conf')):shutil.copy2(src,d/'before'/name)
 pins=dict(cfg['source_sha256'])
 for name,staged in files.items():
  if name!='pi_fallback_worker.py':pins[name]=sha(p/staged)
 for obj,name in((cfg,'config.json'),(policy,'policy.json')):
  obj['source_sha256']=pins;obj['version']='1.0.63';obj['date_updated']='2026-12-02'
  (d/name).write_text(json.dumps(obj,indent=2))
 override=(unit).read_text();oldworker=sha(r/'pi_fallback_worker.py');oldpolicy=sha(r/'.pi-standby-policy.json')
 assert override.count(oldworker)==override.count(oldpolicy)==1
 (d/'override.conf').write_text(override.replace(oldworker,sha(p/files['pi_fallback_worker.py'])).replace(oldpolicy,sha(d/'policy.json')))
 (d/'pins.json').write_text(json.dumps(pins,indent=2));(d/'prepared.json').write_text(json.dumps(dict(utc=time.time(),pins=len(pins),files={n:sha(p/s)for n,s in files.items()}),indent=2))
 print('Paired cutover prepared and backed up; production unchanged')
elif sys.argv[1]=='apply':
 assert(d/'prepared.json').exists()and(h/'claims-paused').read_text()=='Pi memory fix staged cutover 2026-12-02\n'
 for name,staged in files.items():
  assert sha(p/staged)==json.loads((d/'prepared.json').read_text())['files'][name]
  before=d/'before'/name
  if before.exists():assert sha(r/name)==sha(before)
  else:assert not(r/name).exists()
 for live,saved in((h/'config.json','config.json'),(r/'.pi-standby-policy.json','policy.json'),(unit,'override.conf')):
  assert live.read_bytes()==(d/'before'/saved).read_bytes(),'Production changed after backup'
 idle();drained(json.loads((h/'config.json').read_text()))
 try:
  for u in reversed(services):run('systemctl','stop',u)
  for name,staged in files.items():install(p/staged,r/name)
  install(d/'config.json',h/'config.json');install(d/'policy.json',r/'.pi-standby-policy.json')
  run('install','-m','644',d/'override.conf',unit);run('systemctl','daemon-reload')
  for u in services:run('systemctl','start',u)
  wait_health();cfg=json.loads((h/'config.json').read_text())
  spec=importlib.util.spec_from_file_location('deployed_worker',r/'pi_fallback_worker.py');worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
  verified_cfg=dict(cfg);verified_cfg.update(json.loads((r/'.pi-standby-policy.json').read_text()))
  worker.verify(r,verified_cfg,sha(r/'pi_fallback_worker.py'))
  assert worker.VERSION=='1.0.2'and worker.UPDATED=='2026-12-02'
  assert all(sha(r/n)==v for n,v in cfg['source_sha256'].items())and len(cfg['source_sha256'])==171
  assert cfg['source_sha256']==json.loads((r/'.pi-standby-policy.json').read_text())['source_sha256']
  for current,saved in((cfg,json.loads((d/'before/config.json').read_text())),(json.loads((r/'.pi-standby-policy.json').read_text()),json.loads((d/'before/policy.json').read_text()))):
   assert {k:v for k,v in current.items()if k not in('version','date_updated','source_sha256')}=={k:v for k,v in saved.items()if k not in('version','date_updated','source_sha256')}
  assert get('about')['version']=='1.2.135'and get('about')['date_updated']=='2026-12-02'
  assert sha(r/'pi_standby_supervisor.py')=='9291d9ffc7d6d19641aa4d452b4bcfc53d7e64a83371b02b1b51b0c74bca64aa'
  assert subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','CPUQuotaPerSecUSec','--value'],text=True).strip()=='1s'
  effective=subprocess.check_output(['systemctl','show','blink-pi-standby.service','-p','ExecStart','--value'],text=True)
  assert sha(r/'pi_fallback_worker.py')in effective and sha(r/'.pi-standby-policy.json')in effective
  for _ in range(30):
   status=json.loads((h/'pi-fallback/supervisor-status.json').read_text())
   if status['state']=='standby'and not status['model_process_started']and time.time()-status['updated_at']<12:break
   time.sleep(1)
  assert status['state']=='standby'and not status['model_process_started']
  result=dict(passed=True,utc=time.time(),controller_version='1.2.135',helper_version='1.0.63',worker_version='1.0.2',date_updated='2026-12-02',production_threads='1/1/1',cpu_quota='100%',rss_guard_mib=1536,source_pins=171,assets_verified=True,about=get('about'),backup=str(d),supervisor_status=status)
  result.update(paired_pin_manifest_sha256=sha(d/'pins.json'),other_configuration_unchanged=True,frame_cache_mib_per_bank=64,frame_banks=2,pi_standby_only=True)
  (d/'deployed.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
 except BaseException as exc:
  restore();(d/'failed.json').write_text(json.dumps(dict(error=repr(exc),rolled_back=True)));raise
elif sys.argv[1]=='rollback':
 restore();print('Previous Pi source/configuration restored')
else:raise ValueError('Unknown phase')
