from pathlib import Path
from urllib.request import urlopen
import os,time,subprocess,json
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');OWN='Pi compact reference preparation20261210\n';child=None;owned=False
def health():
 for ep in('health','liveview/status','liveview/recording'):
  t=time.monotonic()
  with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as r:v=json.load(r)
  if time.monotonic()-t>1.5 or(ep=='health'and v.get('status')!='ok'):raise RuntimeError('Controller response guard')
  if(ep=='liveview/status'and v.get('active'))or(ep=='liveview/recording'and v.get('state')not in('idle','saved')):raise RuntimeError('Live View/recording priority')
def existing_preparation():
 for p in Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   argv=(p/'cmdline').read_bytes().split(b'\0')
   if not any(x==b'pc_helper_bridge.py'or x.endswith(b'/pc_helper_bridge.py')for x in argv[:4]):continue
   cg=Path('/sys/fs/cgroup')/(p/'cgroup').read_text().split('0::',1)[1].strip().lstrip('/')
   if(cg/'cpu.max').read_text().strip()=='50000 100000':return True
  except(OSError,IndexError):continue
 return False
try:
 health();fd=os.open(M,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w')as f:f.write(OWN)
 owned=True;until=time.time()+120
 while existing_preparation():
  health()
  if time.time()>until:raise TimeoutError('Existing light preparation did not finish')
  time.sleep(3)
 child=subprocess.Popen(['/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(P/'probe.py')]);started=time.time()
 while child.poll()is None:
  health()
  if time.time()-started>250:raise TimeoutError('Private preparation deadline')
  time.sleep(3)
 assert child.returncode==0;result=json.loads((P/'result.json').read_text());assert result['passed'],'Private reference dependency comparison failed'
 (P/'host-result.json').write_text(json.dumps({'passed':True,'completed_utc':time.time(),'live_inference_and_commits_not_interrupted':True}))
except BaseException as e:
 import traceback
 (P/'host-result.json').write_text(json.dumps({'passed':False,'error':repr(e),'traceback':traceback.format_exc(),'utc':time.time()}))
finally:
 if child and child.poll()is None:child.terminate();child.wait(timeout=10)
 if owned and M.exists()and M.read_text()==OWN:M.unlink()
