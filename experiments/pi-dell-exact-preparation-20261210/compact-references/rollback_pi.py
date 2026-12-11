"""Restore the backed-up source-only transaction; never edit catalog or retained packets."""
from pathlib import Path
from urllib.request import urlopen
import json,shutil,subprocess,time,hashlib
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');B=P/'production-backup'
assert(H/'claims-paused').read_text()=='BlinkDRS compact reference rollout20261210\n'
def api(e):
 with urlopen('http://127.0.0.1:8000/api/v1/'+e,timeout=3)as response:return json.load(response)
if B.exists():
 assert not api('liveview/status')['active']and api('liveview/recording')['state']in('idle','saved')
 subprocess.run(['sudo','-n','systemctl','stop','blink-pi-standby'],check=True)
 for n in('pc_helper_snapshot.py','pc_helper_bridge.py','release_info.py'):shutil.copy2(B/n,R/n)
 shutil.copy2(B/'helper-config.json',H/'config.json');shutil.copy2(B/'standby-policy.json',R/'.pi-standby-policy.json')
 subprocess.run(['sudo','-n','install','-m','644',str(B/'standby-dropin.conf'),(B/'standby-dropin-path.txt').read_text()],check=True)
 for args in(('daemon-reload',),('start','blink-pi-standby'),('restart','blink-dvr')):subprocess.run(['sudo','-n','systemctl',*args],check=True)
 until=time.time()+45
 while time.time()<until:
  try:
   assert api('about')['version']=='1.2.139'and api('health')['status']=='ok';break
  except Exception:time.sleep(1)
 else:raise RuntimeError('Restored Pi failed health verification')
 c=json.loads((H/'config.json').read_text());assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items())
(P/'rollback-proof.json').write_text(json.dumps(dict(passed=True,utc=time.time())))
