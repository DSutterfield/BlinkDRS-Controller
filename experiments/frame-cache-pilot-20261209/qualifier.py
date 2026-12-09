"""Independent low-priority private-test observer 1.0.1, 2026-12-09."""
from pathlib import Path
import os,sys,json,time,subprocess,signal,traceback,math
from urllib.request import urlopen
P=Path('/home/dan/BlinkDVR/.deployment-checks/frame-cache-pilot-20261209');plan_name=sys.argv[1];plan=json.loads((P/plan_name).read_text());prefix=plan_name.replace('.json','');unit=None;results=[];samples=[];started=time.time();error=None
sys.path.insert(0,'/home/dan/BlinkDRS-Controller');from pi_standby_supervisor import memory_budget

def save(phase,**fields):(P/(prefix+'-status.json')).write_text(json.dumps(dict(utc=time.time(),phase=phase,results=results,**fields),indent=2))
def stop_signal(*args):raise RuntimeError('Observer stop requested')
signal.signal(signal.SIGTERM,stop_signal)
def unit_state(name):
 text=subprocess.check_output(['systemctl','show',name,'-p','MainPID','-p','ActiveState','-p','MemoryCurrent','-p','MemoryPeak','-p','Result','-p','ExecMainStatus','-p','ControlGroup'],text=True)
 return dict(l.split('=',1)for l in text.splitlines())
def check(counter,pid=0):
 row={'utc':time.time(),'unit':unit,'api':{}}
 for ep in ['health','liveview/status','liveview/recording']+(['clips?limit=20']if counter%5==0 else[]):
  t=time.monotonic()
  with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as r:v=json.load(r)
  seconds=time.monotonic()-t;row['api'][ep]=dict(seconds=seconds,ok=True)
  if seconds>1.5:raise RuntimeError('Controller latency guard: '+ep)
  if ep=='health'and v.get('status')!='ok':raise RuntimeError('Controller health guard')
  if(ep=='liveview/status'and v.get('active'))or(ep=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Live View/recording priority')
 good,available,rss=memory_budget(pid if pid else None);row.update(available_bytes=available,rss_bytes=rss,temperature_c=int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000)
 if not good:raise RuntimeError('Memory/reserve guard')
 if row['temperature_c']>=75:raise RuntimeError('Temperature guard')
 samples.append(row)
 with(P/(prefix+'-samples.jsonl')).open('a')as f:f.write(json.dumps(row)+'\n')
 return row
try:
 save('waiting_for_control')
 while not(P/'control/complete.json').exists():time.sleep(5)
 assert json.loads((P/'control/complete.json').read_text())['cutoff_snapshot_written']
 save('unit_tests')
 command=['sudo','-n','systemd-run','--quiet','--wait','--pipe','--unit=blink-frame-cache-tests2-20261209','--uid=dan','-p','CPUQuota=100%','-p','MemoryMax=1536M','-p','MemorySwapMax=0','-p','Nice=19','/usr/bin/env','OMP_NUM_THREADS=1','OPENBLAS_NUM_THREADS=1','BLINK_ROUTE_VALIDATION_CACHE_MB=0','/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(P/'pi-unit.py')]
 result=subprocess.run(command,capture_output=True,text=True);(P/'pi-tests.txt').write_text(result.stdout+result.stderr)
 if result.returncode:raise RuntimeError('Pi unit tests failed; production unchanged')
 save('starting');check(0)
 for n,item in enumerate(plan):
  cid=item['catalog_id'];arm=item['arm'];runid=item['run_id'];unit='blink-frame-qual-'+runid+'-20261209.service';assert '/'not in runid and len(runid)<48
  assert not(P/'runs'/runid).exists();check(0)
  subprocess.run(['sudo','-n','systemd-run','--quiet','--unit='+unit,'--uid=dan','-p','CPUQuota=100%','-p','MemoryMax=1536M','-p','MemorySwapMax=0','-p','Nice=19','-p','IOWeight=1','-p','RuntimeMaxSec=15min','/usr/bin/env','BLINK_AI_THREADS=1','BLINK_AI_CV_THREADS=1','BLINK_PROPOSAL_THREADS=1','OMP_NUM_THREADS=1','OPENBLAS_NUM_THREADS=1','/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(P/'case.py'),str(cid),runid,arm],check=True)
  t=time.monotonic();peak=0;kernel_peak=0;counter=0;seen=False;limits={}
  while True:
   state=unit_state(unit);pid=int(state.get('MainPID','0'));seen|=bool(pid)
   if seen and state['ActiveState']not in('active','activating','deactivating'):break
   if not seen and time.monotonic()-t>20:raise RuntimeError('Private unit failed to start')
   cg=Path('/sys/fs/cgroup')/state.get('ControlGroup','').lstrip('/')
   if pid and(cg/'memory.peak').exists():
    kernel_peak=max(kernel_peak,int((cg/'memory.peak').read_text()))
    limits={name:(cg/name).read_text().strip()for name in ['memory.max','memory.swap.max','cpu.max']}
    assert limits=={'memory.max':'1610612736','memory.swap.max':'0','cpu.max':'100000 100000'},'Unexpected private resource limits'
   sample=check(counter,pid);counter+=1;peak=max(peak,sample['rss_bytes']);progress=P/'runs'/runid/'progress.json';stage=json.loads(progress.read_text())if progress.exists()else{}
   save('profiling',catalog_id=cid,arm=arm,run_id=runid,stage=stage.get('phase'),elapsed=time.monotonic()-t,rss_peak=peak,unit=unit)
   if time.monotonic()-t>840:raise RuntimeError('Private case elapsed-time guard')
   time.sleep(4)
  file=P/'runs'/runid/'result.json';r=json.loads(file.read_text());summary={k:r.get(k)for k in ['catalog_id','run_id','arm','passed','total_seconds','replay_seconds','error','retained_observations_exact','recovered_sha256','prepared_sha256']};summary.update(rss_peak_bytes=peak,kernel_memory_peak_bytes=kernel_peak,verified_limits=limits,unit_result=state.get('Result'),unit_exit=state.get('ExecMainStatus'));
  if arm!='baseline':
   base=(P/'runs'/('base-'+str(cid))/'result.json')if cid==42069 else Path('/home/dan/BlinkDVR/.deployment-checks/water-profile-20261209/runs')/('base-'+str(cid))/'result.json'
   b=json.loads(base.read_text());summary['baseline_quality_exact']=all(r.get(key)==b.get(key)for key in ['recovered_sha256','prepared_sha256'])
  summary['hardened_cache']=r.get('hardened_cache')
  if arm=='hardened':
   cache=r.get('hardened_cache',{});assert cache.get('enabled')and cache.get('completed')and cache.get('frames_cleared')and cache.get('hits',0)>0 and cache.get('allocation_fallbacks',0)==0
   assert cache['peak_bytes']<=128*1024**2
  results.append(summary);save('case_complete',last=summary)
  if summary.get('baseline_quality_exact')is False:raise RuntimeError('Candidate observation/scoring parity failed')
  unit=None
  if not r['passed']:raise RuntimeError('Private case failed: '+str(r.get('error')))
 save('complete',started_utc=started,completed_utc=time.time())
except BaseException as e:
 error=str(e);save('stopped',error=error,traceback=traceback.format_exc())
finally:
 if unit:subprocess.run(['sudo','-n','systemctl','stop',unit],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 (P/(prefix+'-completion.json')).write_text(json.dumps(dict(error=error,results=results,started_utc=started,completed_utc=time.time(),samples=len(samples),production_settings_changed=False),indent=2))
