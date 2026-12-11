"""Pause only new claims; existing inference and completed packets continue."""
from pathlib import Path
from urllib.request import urlopen
import json,sqlite3,time,os
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');OWN='BlinkDRS compact reference rollout20261210\n'
assert json.loads((P/'qualification.json').read_text())['passed']and json.loads((P/'result.json').read_text())['passed']
fd=os.open(M,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
with os.fdopen(fd,'w')as f:f.write(OWN)
started=time.time();(P/'drain-start.json').write_text(json.dumps(dict(utc=started)))
try:
 while time.time()-started<1200:
  assert M.read_text()==OWN
  with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as c:
   active=[dict(catalog_id=r[0],owner=r[1])for r in c.execute("SELECT catalog_id,owner FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))]
  payload={}
  for ep in('health','liveview/status','liveview/recording'):
   with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:payload[ep]=json.load(r)
  idle=not active and not payload['liveview/status']['active']and payload['liveview/recording']['state']in('idle','saved')and payload['health']['status']=='ok'
  (P/'drain-state.json').write_text(json.dumps(dict(utc=time.time(),active=active,idle=idle)))
  time.sleep(3)
finally:
 # During source replacement, stay paused if an interrupted deployment requires rollback.
 if not(P/'deploy-in-progress').exists()and M.exists()and M.read_text()==OWN:M.unlink()
