"""Resource/priority observer; stops only its own private case on a guard trip."""
from pathlib import Path
from urllib.request import urlopen
import subprocess,json,time,sys,traceback
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-prepi-20261210');runid=sys.argv[1];expected_memory=sys.argv[2]if len(sys.argv)>2 else'1610612736';unit='blink-prepi-cache64-attempt2-20261210.service';samples=[];error=None;start=time.time();seen=False
try:
 for iteration in range(240):
  m=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');assert m.exists()and m.read_text()=='Dell pre-Pi profiling20261210\n','Live claims resumed; stop only owned private qualification'
  text=subprocess.check_output(['systemctl','show',unit,'-p','MainPID','-p','ActiveState','-p','ControlGroup','-p','Result'],text=True);s=dict(l.split('=',1)for l in text.splitlines());pid=int(s['MainPID']);seen|=bool(pid)
  if seen and s['ActiveState']not in('active','activating','deactivating'):break
  if not seen and time.time()-start>20:raise RuntimeError('Private case failed to start')
  row={'utc':time.time(),'api':{},'pid':pid}
  for e in ['health','liveview/status','liveview/recording']+(['clips?limit=20']if iteration%5==0 else[]):
   t=time.monotonic()
   with urlopen('http://127.0.0.1:8000/api/v1/'+e,timeout=2)as r:v=json.load(r)
   elapsed=time.monotonic()-t;row['api'][e]=elapsed
   if elapsed>1.5:raise RuntimeError('Controller latency guard')
   if e=='health'and v['status']!='ok':raise RuntimeError('Controller health guard')
   if(e=='liveview/status'and v.get('active'))or(e=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Live View/recording priority')
  cg=Path('/sys/fs/cgroup')/s['ControlGroup'].lstrip('/');row['resources']={n:(cg/n).read_text().strip()for n in ['memory.current','memory.peak','memory.max','memory.swap.max','memory.events','cpu.max']}if pid else{};row['available_bytes']=int(next(l for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:')).split()[1])*1024
  if row['available_bytes']<512*1024**2:raise RuntimeError('Host reserve guard')
  if pid:assert row['resources']['memory.max']==expected_memory and row['resources']['cpu.max']=='100000 100000'and row['resources']['memory.swap.max']=='0'
  samples.append(row)
  with(P/(runid+'-samples.jsonl')).open('a')as f:f.write(json.dumps(row)+'\n')
  time.sleep(4)
 else:raise RuntimeError('Private case deadline')
except BaseException as e:error=type(e).__name__+': '+str(e);subprocess.run(['sudo','-n','systemctl','stop',unit],check=True)
finally:(P/(runid+'-observer.json')).write_text(json.dumps(dict(error=error,samples=len(samples),finished_utc=time.time(),production_not_stopped=True),indent=2))
