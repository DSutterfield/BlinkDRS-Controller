"""Stage/enable bounded controller verifier seam1.0.0,2026-12-13."""
from pathlib import Path
from contextlib import closing
from urllib.request import urlopen
import json,os,hashlib,shutil,sqlite3,time,subprocess,pwd
P=Path(__file__).resolve().parent;R=Path('/home/dan/BlinkDRS-Controller');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');ROOT=Path('/var/lib/blinkdrs-verifier')
assert os.geteuid()==pwd.getpwnam('dan').pw_uid
v=json.loads((P/'safety-results.json').read_text());assert v['passed']and v['tests']>=136
cfg=json.loads((H/'config.json').read_text());assert cfg['max_slots']==3 and not cfg.get('dell_verifier_pilot')
expected=json.loads(Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210/expected-pi-runtime.json').read_text())
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert all(h(R/n)==v['sha256']for n,v in expected['files'].items())
with closing(sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=2))as c:
 assert c.execute("select count(*) from pc_helper_leases where status='leased'").fetchone()[0]==0,'Drain active work first'
for ep,key,values in [('liveview/status','active',[False]),('liveview/recording','state',['idle','saved'])]:
 with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=2)as f:assert json.load(f)[key]in values
marker=H/'claims-paused';assert json.loads(marker.read_text())['owner']=='dell-live-pilot-20261213'
B=P/'controller-backup';B.mkdir(mode=0o700)
for n in ['pc_helper_queue.py','pc_helper_bridge.py','release_info.py']:shutil.copyfile(R/n,B/n)
shutil.copyfile(H/'config.json',B/'config.json');os.chmod(B/'config.json',0o600)
T=R/'tools/dell-verifier';assert not T.exists(),'Inspect existing verifier app before overwriting';T.mkdir(parents=True)
app=['live_provider.py','verifier_inputs.py','verifier_receipt.py','verifier_wire.py','handoff_boundary.py']
manifest=json.loads((P/'source-manifest.json').read_text())
for n in app+['pc_helper_queue.py','pc_helper_bridge.py','release_info.py']:assert h(P/n)==manifest[n]
for n in app:shutil.copyfile(P/n,T/n)
for n in ['pc_helper_queue.py','pc_helper_bridge.py','release_info.py']:
 tmp=R/(n+'.live-pilot');shutil.copyfile(P/n,tmp);os.replace(tmp,R/n);cfg['source_sha256'][n]=h(R/n)
cfg['verifier_app_sha256']={n:h(T/n)for n in app}
# Install disabled. A separate, root-matched short-lived grant starts the pilot.
cfg['dell_verifier_pilot']=None
tmp=H/'config.live-pilot.json';tmp.write_text(json.dumps(cfg,indent=2));os.chmod(tmp,0o600);os.replace(tmp,H/'config.json')
new=dict(expected);new['files']={n:dict(v)for n,v in expected['files'].items()}
for n in ['pc_helper_queue.py','pc_helper_bridge.py','release_info.py']:new['files'][n]['sha256']=h(R/n)
(P/'expected-pi-runtime.json').write_text(json.dumps(new,indent=2))
(P/'controller-deploy-proof.json').write_text(json.dumps(dict(passed=True,core='1.2.141',pi_threads=1,max_slots=3,live_offload_enabled=False,backed_up=True),indent=2))
print('Controller seam installed disabled; claims stay drained until health checks.')
