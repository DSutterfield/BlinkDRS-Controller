from pathlib import Path
from urllib.request import urlopen
import json,time,hashlib,os,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller');M=H/'claims-paused'
assert M.read_text()=='BlinkDRS compact reference rollout20261210\n'
assert json.loads((P/'pi-deploy-result.json').read_text())['passed']and json.loads((P/'dell-ready-proof.json').read_text())['passed']and time.time()-json.loads((P/'dell-ready-proof.json').read_text())['utc']<120
with urlopen('http://127.0.0.1:8000/api/v1/about',timeout=3)as response:assert json.load(response)['version']=='1.2.140'
c=json.loads((H/'config.json').read_text());assert c['max_slots']==3 and c['validation_frame_cache_mb']==128 and c['prepared_identity_scoring']is True and c['bounded_reference_export']is False
assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items())
c['bounded_reference_export']=True;t=H/'config.reference-enable.json';t.write_text(json.dumps(c,indent=2));os.chmod(t,0o600);t.replace(H/'config.json')
start=time.time();cfg=dict(start_utc=start,end_utc=start+1200,pi_threads=1,dell_workers=3,prepared_scoring=True,frame_cache_mb=128)
(P/'live-config.json').write_text(json.dumps(cfg,indent=2));subprocess.run(['sudo','-n','systemd-run','--quiet','--unit=blink-reference-live-20261210','--uid=dan','-p','CPUQuota=20%','-p','MemoryMax=128M','-p','MemorySwapMax=0','-p','Nice=19','-p','RuntimeMaxSec=22min','/usr/bin/python3','-B',str(P/'live_observer.py')],check=True)
(P/'deploy-in-progress').unlink();M.unlink();subprocess.run(['sudo','-n','systemctl','stop','blink-reference-rollout-drain-20261210'],check=True)
(P/'claims-resumed.json').write_text(json.dumps(dict(utc=time.time(),bounded_reference_export=True,pi_threads=1,dell_workers=3)))
print(json.dumps(dict(pilot_minutes=20,**cfg)))
