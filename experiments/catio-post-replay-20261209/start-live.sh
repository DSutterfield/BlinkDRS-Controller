set -eu
python3 - <<'PY'
from pathlib import Path
import json,time,subprocess,os,hashlib,sqlite3
from urllib.request import urlopen
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');R=Path('/home/dan/BlinkDRS-Controller');D=P/'live';M=H/'claims-paused'
def read(p):return json.loads(p.read_text())
def api(e):
 with urlopen('http://127.0.0.1:8000/api/v1/'+e,timeout=3)as r:return json.load(r)
assert read(P/'pi-deploy-result.json')['passed'];assert read(P/'dell-ready-proof.json')['passed']and time.time()-read(P/'dell-ready-proof.json')['utc']<120
assert M.read_text()=='BlinkDRS Catio scoring 20261209\n';assert api('health')['status']=='ok'and api('about')['version']=='1.2.139';assert not api('liveview/status')['active']and api('liveview/recording')['state']in('idle','saved')
c=read(H/'config.json');assert c['max_slots']==3 and c['validation_frame_cache_mb']==128 and c.get('prepared_identity_scoring')is False and len(c['source_sha256'])==172
assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==h for n,h in c['source_sha256'].items())
D.mkdir(exist_ok=False);(D/'cache-audit').mkdir();start=time.time()+3;cfg=dict(db='/home/dan/BlinkDVR/blink_catalog.db',window_start_utc=start,window_end_utc=start+1800,stop_utc=start+1803,sampling_seconds=10,pi_threads=1,dell_workers=3,cache_mb=128,prepared_scoring=True)
(D/'config.json').write_text(json.dumps(cfg,indent=2));(D/'setup.json').write_text(json.dumps(dict(utc=time.time(),config=cfg,source_sha256=c['source_sha256'],observer_sha256=hashlib.sha256((P/'live-observer.py').read_bytes()).hexdigest()),indent=2))
for unit,script,args in [('blink-catio-live-20261209','live-observer.py',['--config',str(D/'config.json')]),('blink-catio-live-guard-20261209','live-guard.py',[])]:
 subprocess.run(['sudo','-n','systemd-run','--quiet','--unit='+unit,'--uid=dan','-p','CPUQuota=50%','-p','MemoryMax=192M','-p','MemorySwapMax=0','-p','Nice=19','-p','RuntimeMaxSec=33min','/usr/bin/python3','-B',str(P/script),*args],check=True)
c['prepared_identity_scoring']=True;c['validation_cache_audit_directory']=str(D/'cache-audit');t=H/'config.frame-cache-enable.json';t.write_text(json.dumps(c,indent=2));os.chmod(t,0o600);os.replace(t,H/'config.json')
while time.time()<start:time.sleep(.1)
assert M.read_text()=='BlinkDRS Catio scoring 20261209\n';M.unlink();(D/'claims-resumed.json').write_text(json.dumps(dict(utc=time.time(),cache_mb=128,prepared_scoring=True)))
print(json.dumps(dict(pilot_minutes=30,start_utc=start,end_utc=start+1800,pi_threads=1,dell_workers=3,cache_mb=128,prepared_scoring=True)))
PY
