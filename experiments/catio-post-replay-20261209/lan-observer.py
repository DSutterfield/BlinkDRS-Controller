from pathlib import Path
from urllib.request import urlopen
import time,json
p=Path(__file__).resolve().parent;end=time.time()+7200;stop=p/'lan-stop';target=p/'lan-samples.jsonl';print('LAN controller responsiveness observer started',flush=True)
while time.time()<end and not stop.exists():
 row={'utc':time.time(),'api':{}}
 for ep in ['health','clips?limit=20','liveview/status','liveview/recording']:
  t=time.monotonic()
  try:
   with urlopen('http://192.168.0.124:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
   row['api'][ep]={'ok':True,'seconds':time.monotonic()-t}
  except Exception as e:row['api'][ep]={'ok':False,'seconds':time.monotonic()-t,'error':type(e).__name__}
 with target.open('a')as f:f.write(json.dumps(row)+'\n')
 time.sleep(10)
print('LAN observer finished',flush=True)
