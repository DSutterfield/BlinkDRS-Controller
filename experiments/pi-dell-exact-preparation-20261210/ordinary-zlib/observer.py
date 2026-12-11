from pathlib import Path
from urllib.request import urlopen
import subprocess,time,json,traceback
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-exact-preparation-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');OWN='Pi exact preparation private comparison 20261210\n';start=time.time();seen=False
try:
 while time.time()-start<2700:
  info=dict(x.split('=',1)for x in subprocess.check_output(['systemctl','show','blink-exact-preparation-20261210','-p','ActiveState','-p','ControlGroup'],text=True).splitlines());active=info['ActiveState']in('active','activating');seen|=active
  if seen and not active:break
  if not active and time.time()-start>20:raise RuntimeError('Private unit did not start')
  row={'utc':time.time(),'api':{}}
  for ep in('health','liveview/status','liveview/recording','clips?limit=20'):
   t=time.monotonic()
   with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as r:v=json.load(r)
   elapsed=time.monotonic()-t;row['api'][ep]=elapsed
   if elapsed>1.5 or(ep=='health'and v['status']!='ok'):raise RuntimeError('Controller response guard')
   if(ep=='liveview/status'and v.get('active'))or(ep=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Live View/recording priority')
  cg=Path('/sys/fs/cgroup')/info['ControlGroup'].lstrip('/')
  if active:row['resources']={n:(cg/n).read_text().strip()for n in('cpu.max','memory.current','memory.peak','memory.events','memory.max','memory.swap.max','io.stat')}
  row['available_bytes']=int(next(l for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:')).split()[1])*1024
  if row['available_bytes']<512*1024**2:raise RuntimeError('Host reserve guard')
  with(P/'observer-samples.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
  tmp=P/'heartbeat.observer.partial';tmp.write_text(json.dumps({'expires':time.time()+75}));tmp.replace(P/'heartbeat.json');time.sleep(4)
 else:raise TimeoutError('Private observer deadline')
 (P/'observer-result.json').write_text(json.dumps({'passed':True,'utc':time.time()}))
except BaseException as e:
 subprocess.run(['sudo','-n','systemctl','stop','blink-exact-preparation-20261210.service'],check=True)
 (P/'observer-result.json').write_text(json.dumps({'passed':False,'error':repr(e),'traceback':traceback.format_exc(),'utc':time.time()}))
finally:
 if M.exists()and M.read_text()==OWN:M.unlink()
